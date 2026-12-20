import os
import re
import time
import sqlite3
from datetime import datetime, timedelta
from functools import wraps
import requests
from openpyxl import Workbook, load_workbook
from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, session, g, flash, jsonify
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import check_password_hash

load_dotenv()  # lê o arquivo .env

app = Flask(__name__)
app.json.ensure_ascii = False

app.secret_key = os.environ["SECRET_KEY"]
csrf = CSRFProtect(app)


app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE") == "1",
    PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
)

DATABASE = "loja.db"
EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
# ---------- Banco de dados ----------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(error):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DATABASE)
    db.execute("""
        CREATE TABLE IF NOT EXISTS produtos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            categoria TEXT NOT NULL,
            preco REAL NOT NULL,
            descricao TEXT
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS pedidos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cliente TEXT NOT NULL,
            email TEXT NOT NULL,
            total REAL NOT NULL,
            criado_em TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    # Só insere os produtos de exemplo se a tabela estiver vazia
    if db.execute("SELECT COUNT(*) FROM produtos").fetchone()[0] == 0:
        db.executemany(
            "INSERT INTO produtos (nome, categoria, preco, descricao) VALUES (?, ?, ?, ?)",
            [
                ("Capacete de Segurança", "Cabeça", 24.90, "Aba frontal, com carneira e jugular."),
                ("Óculos de Proteção", "Olhos", 12.50, "Lente incolor antirrisco e antiembaçante."),
                ("Protetor Auricular Plug", "Audição", 3.90, "Silicone, reutilizável, com cordão."),
                ("Luva de Raspa", "Mãos", 18.00, "Cano curto, ideal para soldagem leve."),
                ("Bota de Segurança", "Pés", 89.90, "Bico de composite, solado antiderrapante."),
                ("Máscara PFF2", "Respiratória", 4.50, "Proteção contra poeiras e névoas."),
                ("Colete Refletivo", "Corpo", 29.90, "Alta visibilidade, fechamento em velcro."),
                ("Cinto Paraquedista", "Altura", 159.90, "Para trabalho em altura, 3 pontos de ancoragem."),
            ],
        )

       # Novas colunas (só adiciona se ainda não existirem)
    colunas = [r[1] for r in db.execute("PRAGMA table_info(produtos)").fetchall()]
    novas = {
        "estoque": "INTEGER NOT NULL DEFAULT 0",
        "ca": "TEXT",
        "validade_ca": "TEXT",
        "fabricante": "TEXT",
    }
    for nome, tipo in novas.items():
        if nome not in colunas:
            db.execute(f"ALTER TABLE produtos ADD COLUMN {nome} {tipo}")

    # Estoque inicial só para produtos que ainda estão com 0
    db.execute("UPDATE produtos SET estoque = 50 WHERE estoque = 0")

    db.commit()
    db.close()


# ---------- Utilidades ----------
@app.template_filter("brl")
def brl(valor):
    texto = f"{valor:,.2f}"
    return "R$ " + texto.replace(",", "X").replace(".", ",").replace("X", ".")


@app.context_processor
def info_carrinho():
    carrinho = session.get("carrinho", {})
    return {"qtd_carrinho": sum(carrinho.values())}

ARQUIVOS_IMAGEM = {
    1: "capacete-seguranca",
    2: "oculos-protecao",
    3: "protetor-auricular",
    4: "luva-raspa",
    5: "bota-seguranca",
    6: "mascara-pff2",
    7: "colete-refletivo",
    8: "cinto-paraquedista",
}

@app.context_processor
def utilidades_imagem():
    def imagem_produto(produto_id):
        pasta = os.path.join(app.static_folder, "images", "produtos")
        nome = ARQUIVOS_IMAGEM.get(produto_id)
        if nome:
            for ext in ("jpg", "jpeg", "png", "webp"):
                if os.path.exists(os.path.join(pasta, f"{nome}.{ext}")):
                    return url_for("static", filename=f"images/produtos/{nome}.{ext}")
        return url_for("static", filename="images/produtos/default.svg")
    return {"imagem_produto": imagem_produto}

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
EXCEL_PATH = os.path.join(BASE_DIR, "pedidos.xlsx")


def _texto_seguro(valor):
    valor = str(valor)
    return "'" + valor if valor[:1] in ("=", "+", "-", "@") else valor


def registrar_pedido_excel(pedido_id, nome, email, itens):
    if os.path.exists(EXCEL_PATH):
        wb = load_workbook(EXCEL_PATH)
        ws = wb.active
    else:
        wb = Workbook()
        ws = wb.active
        ws.append(["pedido_id", "data_hora", "cliente", "email",
                   "produto", "quantidade", "subtotal"])
    agora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for item in itens:
       ws.append([
            pedido_id, agora, _texto_seguro(nome), _texto_seguro(email),
            (item["produto"]["nome"] if "produto" in item else item.get("nome", "")),
            item["qtd"], round(item["subtotal"], 2),
        ])
       
    wb.save(EXCEL_PATH)

def notificar_power_automate(dados):
    url = os.environ.get("POWER_AUTOMATE_URL")
    if not url:
        return
    resposta = requests.post(url, json=dados, timeout=5)
    resposta.raise_for_status()

# ---------- Rotas ----------
@app.route("/")
def index():
    db = get_db()
    categoria = request.args.get("categoria")
    busca = request.args.get("q", "").strip()

    sql = "SELECT * FROM produtos WHERE 1=1"
    params = []
    if categoria:
        sql += " AND categoria = ?"
        params.append(categoria)
    if busca:
        sql += " AND nome LIKE ?"
        params.append(f"%{busca}%")

    produtos = db.execute(sql, params).fetchall()
    categorias = db.execute(
        "SELECT DISTINCT categoria FROM produtos ORDER BY categoria"
    ).fetchall()
    return render_template(
        "index.html", produtos=produtos, categorias=categorias,
        ativa=categoria, busca=busca
    )

@app.route("/adicionar/<int:produto_id>", methods=["POST"])
def adicionar(produto_id):
    db = get_db()
    produto = db.execute(
        "SELECT estoque FROM produtos WHERE id = ?", (produto_id,)
    ).fetchone()
    carrinho = session.get("carrinho", {})
    chave = str(produto_id)
    if produto is None:
        flash("Produto não encontrado.")
    elif carrinho.get(chave, 0) + 1 > produto["estoque"]:
        flash("Quantidade indisponível em estoque.")
    else:
        carrinho[chave] = carrinho.get(chave, 0) + 1
        session["carrinho"] = carrinho
    return redirect(request.referrer or url_for("index"))


@app.route("/comprar-agora/<int:produto_id>", methods=["POST"])
def comprar_agora(produto_id):
    db = get_db()
    produto = db.execute(
        "SELECT estoque FROM produtos WHERE id = ?", (produto_id,)
    ).fetchone()
    carrinho = session.get("carrinho", {})
    chave = str(produto_id)
    if produto is None:
        flash("Produto não encontrado.")
        return redirect(url_for("index"))
    if carrinho.get(chave, 0) + 1 > produto["estoque"]:
        flash("Quantidade indisponível em estoque.")
        return redirect(url_for("index"))
    carrinho[chave] = carrinho.get(chave, 0) + 1
    session["carrinho"] = carrinho
    return redirect(url_for("ver_carrinho"))

@app.route("/carrinho")
def ver_carrinho():
    db = get_db()
    carrinho = session.get("carrinho", {})
    itens = []
    total = 0
    for pid, qtd in carrinho.items():
        produto = db.execute("SELECT * FROM produtos WHERE id = ?", (pid,)).fetchone()
        if produto:
            subtotal = produto["preco"] * qtd
            total += subtotal
            itens.append({"produto": produto, "qtd": qtd, "subtotal": subtotal})
    return render_template("carrinho.html", itens=itens, total=total)


@app.route("/remover/<int:produto_id>", methods=["POST"])
def remover(produto_id):
    carrinho = session.get("carrinho", {})
    carrinho.pop(str(produto_id), None)
    session["carrinho"] = carrinho
    return redirect(url_for("ver_carrinho"))


@app.route("/atualizar/<int:produto_id>", methods=["POST"])
def atualizar(produto_id):
    db = get_db()
    carrinho = session.get("carrinho", {})
    chave = str(produto_id)
    acao = request.form.get("acao")
    atual = carrinho.get(chave, 0)
    produto = db.execute(
        "SELECT estoque FROM produtos WHERE id = ?", (produto_id,)
    ).fetchone()

    if produto is None or chave not in carrinho:
        flash("Produto não encontrado no carrinho.")
    elif acao == "mais":
        if atual + 1 > produto["estoque"]:
            flash("Quantidade indisponível em estoque.")
        else:
            carrinho[chave] = atual + 1
    elif acao == "menos":
        if atual <= 1:
            carrinho.pop(chave)
        else:
            carrinho[chave] = atual - 1

    session["carrinho"] = carrinho
    return redirect(url_for("ver_carrinho"))

@app.route("/finalizar", methods=["POST"])
def finalizar():
    db = get_db()
    carrinho = session.get("carrinho", {})
    if not carrinho:
        return redirect(url_for("index"))

    # strip() tira espaços das pontas; lower() deixa o e-mail em minúsculas
    nome = request.form.get("nome", "").strip()
    email = request.form.get("email", "").strip().lower()

    if len(nome) < 3 or len(nome) > 100:
        flash("Informe seu nome completo (entre 3 e 100 caracteres).")
        return redirect(url_for("ver_carrinho"))

    if len(email) > 120 or not EMAIL_REGEX.match(email):
        flash("Informe um e-mail válido, por exemplo: nome@exemplo.com.")
        return redirect(url_for("ver_carrinho"))
    
    for pid, qtd in carrinho.items():
        linha = db.execute(
            "SELECT nome, estoque FROM produtos WHERE id = ?", (pid,)
        ).fetchone()
        if linha is None or qtd > linha["estoque"]:
            nome_prod = linha["nome"] if linha else "Produto"
            flash(f"{nome_prod}: quantidade indisponível em estoque.")
            return redirect(url_for("ver_carrinho"))
        
    total = 0
    itens = []

    for pid, qtd in carrinho.items():
        produto = db.execute(
            "SELECT nome, categoria, preco FROM produtos WHERE id = ?", (pid,)
        ).fetchone()
        if produto:
            subtotal = produto["preco"] * qtd
            total += subtotal
            itens.append({
                "nome": produto["nome"],
                "categoria": produto["categoria"],
                "qtd": qtd,
                "subtotal": round(subtotal, 2),
            })

    cursor = db.execute(
        "INSERT INTO pedidos (cliente, email, total) VALUES (?, ?, ?)",
        (nome, email, total),
    )
    db.commit()
    pedido_id = cursor.lastrowid

    for pid, qtd in carrinho.items():
        db.execute(
            "UPDATE produtos SET estoque = estoque - ? WHERE id = ? AND estoque >= ?",
            (qtd, pid, qtd),
        )
    db.commit()

    # Integrações: se falharem, o pedido já está salvo e o cliente não vê erro
    try:
        registrar_pedido_excel(pedido_id, nome, email, itens)
    except Exception:
        app.logger.exception("Falha ao gravar o pedido na planilha")

    try:
        notificar_power_automate({
            "pedido_id": pedido_id,
            "cliente": nome,
            "email": email,
            "total": round(total, 2),
            "itens": itens,
        })
    except Exception:
        app.logger.exception("Falha ao avisar o Power Automate")

    session.pop("carrinho", None)
    return redirect(url_for("sucesso", pedido_id=pedido_id))


@app.route("/sucesso/<int:pedido_id>")
def sucesso(pedido_id):
    return render_template("sucesso.html", pedido_id=pedido_id)

# ---------- Administrador ----------
ADMIN_USUARIO = os.environ.get("ADMIN_USUARIO", "")
ADMIN_SENHA_HASH = os.environ.get("ADMIN_SENHA_HASH", "")
MAX_TENTATIVAS = 5
BLOQUEIO_SEGUNDOS = 15 * 60
tentativas = {}


def admin_required(f):
    @wraps(f)
    def decorada(*args, **kwargs):
        if not session.get("admin"):
            flash("Faça login para acessar a área administrativa.")
            return redirect(url_for("admin_login"))
        return f(*args, **kwargs)
    return decorada


def ip_bloqueado(ip):
    registro = tentativas.get(ip)
    if not registro:
        return False
    if time.time() - registro["inicio"] > BLOQUEIO_SEGUNDOS:
        tentativas.pop(ip, None)
        return False
    return registro["falhas"] >= MAX_TENTATIVAS


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        ip = request.remote_addr
        if ip_bloqueado(ip):
            flash("Muitas tentativas. Aguarde 15 minutos e tente novamente.")
            return render_template("login.html"), 429

        usuario = request.form.get("usuario", "").strip()
        senha = request.form.get("senha", "")
        senha_ok = bool(ADMIN_SENHA_HASH) and check_password_hash(ADMIN_SENHA_HASH, senha)
        usuario_ok = bool(ADMIN_USUARIO) and usuario == ADMIN_USUARIO

        if usuario_ok and senha_ok:
            tentativas.pop(ip, None)
            session.clear()
            session["admin"] = True
            session.permanent = True
            app.logger.info("Login admin com sucesso: ip=%s", ip)
            return redirect(url_for("admin_painel"))

        registro = tentativas.setdefault(ip, {"falhas": 0, "inicio": time.time()})
        registro["falhas"] += 1
        app.logger.warning("Falha de login admin: ip=%s", ip)
        flash("Usuário ou senha inválidos.")
    return render_template("login.html")


@app.route("/admin/logout", methods=["POST"])
def admin_logout():
    session.clear()
    return redirect(url_for("index"))


@app.route("/admin")
@admin_required
def admin_painel():
    db = get_db()
    pedidos = db.execute(
        "SELECT id, cliente, email, total, criado_em FROM pedidos ORDER BY id DESC LIMIT 50"
    ).fetchall()
    produtos = db.execute(
        "SELECT id, nome, categoria, preco, estoque FROM produtos ORDER BY nome"
    ).fetchall()
    return render_template("admin.html", pedidos=pedidos, produtos=produtos)

# ---------- Gestão de produtos e auditoria ----------
CATEGORIAS_PADRAO = ["Altura", "Audição", "Cabeça", "Corpo", "Mãos", "Olhos", "Pés", "Respiratória"]


def garantir_tabela_auditoria(db):
    db.execute("""
        CREATE TABLE IF NOT EXISTS auditoria (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            criado_em TEXT DEFAULT CURRENT_TIMESTAMP,
            usuario TEXT,
            ip TEXT,
            acao TEXT NOT NULL,
            detalhe TEXT
        )
    """)


def registrar_auditoria(acao, detalhe=""):
    db = get_db()
    garantir_tabela_auditoria(db)
    db.execute(
        "INSERT INTO auditoria (usuario, ip, acao, detalhe) VALUES (?, ?, ?, ?)",
        (ADMIN_USUARIO, request.remote_addr, acao, detalhe[:500]),
    )
    db.commit()


def validar_produto(form):
    erros = []
    nome = form.get("nome", "").strip()
    categoria = form.get("categoria", "").strip()
    descricao = form.get("descricao", "").strip()
    fabricante = form.get("fabricante", "").strip()
    ca = form.get("ca", "").strip()
    validade_ca = form.get("validade_ca", "").strip()

    if not 3 <= len(nome) <= 100:
        erros.append("Nome deve ter entre 3 e 100 caracteres.")
    if not 2 <= len(categoria) <= 40:
        erros.append("Categoria deve ter entre 2 e 40 caracteres.")
    if len(descricao) > 300:
        erros.append("Descrição deve ter no máximo 300 caracteres.")
    if len(fabricante) > 100:
        erros.append("Fabricante deve ter no máximo 100 caracteres.")
    if ca and not re.fullmatch(r"\d{1,6}", ca):
        erros.append("CA deve conter apenas números (até 6 dígitos).")
    if validade_ca:
        try:
            datetime.strptime(validade_ca, "%Y-%m-%d")
        except ValueError:
            erros.append("Validade do CA inválida.")

    preco = None
    try:
        preco = round(float(form.get("preco", "").replace(",", ".")), 2)
        if not 0 < preco <= 100000:
            raise ValueError
    except ValueError:
        preco = None
        erros.append("Preço inválido (use um valor entre 0,01 e 100000).")

    estoque = None
    try:
        estoque = int(form.get("estoque", ""))
        if not 0 <= estoque <= 100000:
            raise ValueError
    except ValueError:
        estoque = None
        erros.append("Estoque inválido (número inteiro de 0 a 100000).")

    dados = {
        "nome": nome, "categoria": categoria, "preco": preco,
        "descricao": descricao, "estoque": estoque, "ca": ca or None,
        "validade_ca": validade_ca or None, "fabricante": fabricante or None,
    }
    return dados, erros


@app.route("/admin/produto/novo", methods=["GET", "POST"])
@admin_required
def admin_produto_novo():
    if request.method == "POST":
        dados, erros = validar_produto(request.form)
        if erros:
            for e in erros:
                flash(e)
            return render_template(
                "produto_form.html", produto=dict(request.form),
                titulo="Novo produto", categorias=CATEGORIAS_PADRAO,
            )
        db = get_db()
        cur = db.execute(
            "INSERT INTO produtos (nome, categoria, preco, descricao, estoque, ca, validade_ca, fabricante) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (dados["nome"], dados["categoria"], dados["preco"], dados["descricao"],
             dados["estoque"], dados["ca"], dados["validade_ca"], dados["fabricante"]),
        )
        db.commit()
        registrar_auditoria("produto_criado", f"id={cur.lastrowid} nome={dados['nome']}")
        flash("Produto cadastrado com sucesso.", "sucesso")
        return redirect(url_for("admin_painel"))
    return render_template(
        "produto_form.html", produto={}, titulo="Novo produto", categorias=CATEGORIAS_PADRAO
    )


@app.route("/admin/produto/<int:produto_id>/editar", methods=["GET", "POST"])
@admin_required
def admin_produto_editar(produto_id):
    db = get_db()
    atual = db.execute("SELECT * FROM produtos WHERE id = ?", (produto_id,)).fetchone()
    if atual is None:
        flash("Produto não encontrado.")
        return redirect(url_for("admin_painel"))

    if request.method == "POST":
        dados, erros = validar_produto(request.form)
        if erros:
            for e in erros:
                flash(e)
            return render_template(
                "produto_form.html", produto=dict(request.form),
                titulo="Editar produto", categorias=CATEGORIAS_PADRAO,
            )
        campos = ["nome", "categoria", "preco", "descricao", "estoque", "ca", "validade_ca", "fabricante"]
        mudancas = [
            f"{c}: {atual[c]} -> {dados[c]}"
            for c in campos if str(atual[c] or "") != str(dados[c] or "")
        ]
        db.execute(
            "UPDATE produtos SET nome=?, categoria=?, preco=?, descricao=?, estoque=?, "
            "ca=?, validade_ca=?, fabricante=? WHERE id=?",
            (dados["nome"], dados["categoria"], dados["preco"], dados["descricao"],
             dados["estoque"], dados["ca"], dados["validade_ca"], dados["fabricante"], produto_id),
        )
        db.commit()
        if mudancas:
            registrar_auditoria("produto_editado", f"id={produto_id} " + "; ".join(mudancas))
        flash("Produto atualizado.", "sucesso")
        return redirect(url_for("admin_painel"))

    return render_template(
        "produto_form.html", produto=atual, titulo="Editar produto", categorias=CATEGORIAS_PADRAO
    )


@app.route("/admin/auditoria")
@admin_required
def admin_auditoria():
    db = get_db()
    garantir_tabela_auditoria(db)
    registros = db.execute(
        "SELECT criado_em, usuario, ip, acao, detalhe FROM auditoria ORDER BY id DESC LIMIT 100"
    ).fetchall()
    return render_template("auditoria.html", registros=registros)

# ---------- API (dados em JSON) ----------
@app.route("/api/produtos")
def api_produtos():
    db = get_db()
    categoria = request.args.get("categoria")
    if categoria:
        linhas = db.execute(
            "SELECT * FROM produtos WHERE categoria = ?", (categoria,)
        ).fetchall()
    else:
        linhas = db.execute("SELECT * FROM produtos").fetchall()
    return jsonify([dict(linha) for linha in linhas])


@app.route("/api/produtos/<int:produto_id>")
def api_produto(produto_id):
    db = get_db()
    linha = db.execute(
        "SELECT * FROM produtos WHERE id = ?", (produto_id,)
    ).fetchone()
    if linha is None:
        return jsonify({"erro": "Produto não encontrado"}), 404
    return jsonify(dict(linha))

if __name__ == '__main__':
    init_db()
    app.run(debug=os.environ.get('FLASK_DEBUG') == '1')
