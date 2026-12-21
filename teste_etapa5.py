import os, shutil, sqlite3, subprocess, tempfile
import app as m

tmp = os.path.join(tempfile.mkdtemp(), "teste.db")
shutil.copy("loja.db", tmp)
m.DATABASE = tmp
m.app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)

resultados = []


def check(nome, cond, detalhe=""):
    resultados.append(bool(cond))
    if cond:
        print("OK     " + nome)
    else:
        print("FALHA  " + nome + ("  -> " + detalhe if detalhe else ""))


def linha(where, params=()):
    db = sqlite3.connect(tmp)
    db.row_factory = sqlite3.Row
    r = db.execute("SELECT * FROM produtos WHERE " + where, params).fetchone()
    db.close()
    return r


def form(r, **mud):
    d = {"nome": r["nome"], "categoria": r["categoria"], "preco": str(r["preco"]),
         "descricao": r["descricao"] or "", "estoque": str(r["estoque"]),
         "ca": r["ca"] or "", "validade_ca": r["validade_ca"] or "",
         "fabricante": r["fabricante"] or ""}
    d.update(mud)
    return d


def vai_para_login(resp):
    return resp.status_code == 302 and "/admin/login" in resp.headers.get("Location", "")


c = m.app.test_client()

print("--- Acesso sem login ---")
for rota in ("/admin", "/admin/auditoria", "/admin/produto/novo"):
    check("sem login bloqueia " + rota, vai_para_login(c.get(rota)))

with c.session_transaction() as s:
    s["admin"] = True

print("--- Testes da Etapa 5 ---")
luva = linha("nome LIKE ?", ("Luva%",)) or linha("1=1")
url_edit = "/admin/produto/%d/editar" % luva["id"]

r = c.post(url_edit, data=form(luva, estoque="40"))
check("1. editar estoque da Luva para 40",
      r.status_code == 302 and linha("id=?", (luva["id"],))["estoque"] == 40,
      "status %s" % r.status_code)

antes = linha("id=?", (luva["id"],))
r = c.post(url_edit, data=form(antes, preco="abc"))
html = r.get_data(as_text=True)
depois = linha("id=?", (luva["id"],))
check("2. preco 'abc' e recusado",
      r.status_code == 200 and "inv\u00e1lido" in html and depois["preco"] == antes["preco"])

r = c.post(url_edit, data=form(antes, ca="12ab"))
html = r.get_data(as_text=True)
depois = linha("id=?", (luva["id"],))
check("3. CA '12ab' e recusado",
      r.status_code == 200 and "CA deve conter" in html and depois["ca"] == antes["ca"])

novo = {"nome": "Produto Teste Automatico", "categoria": "Teste", "preco": "10,50",
        "descricao": "Item ficticio", "estoque": "5", "ca": "", "validade_ca": "",
        "fabricante": ""}
r = c.post("/admin/produto/novo", data=novo)
p = linha("nome=?", (novo["nome"],))
loja = c.get("/").get_data(as_text=True)
check("4. novo produto cadastrado e aparece na loja",
      r.status_code == 302 and p is not None and "Produto Teste Automatico" in loja)

aud = c.get("/admin/auditoria")
h = aud.get_data(as_text=True)
check("5. auditoria registra criacao e edicao",
      aud.status_code == 200 and "produto_criado" in h and "produto_editado" in h)

c.post("/admin/logout")
check("6. depois de sair, /admin/auditoria volta para o login",
      vai_para_login(c.get("/admin/auditoria")))

print("--- Extras de seguranca ---")
if p is not None:
    c2 = m.app.test_client()
    for _ in range(7):
        c2.post("/adicionar/%d" % p["id"])
    with c2.session_transaction() as s:
        qtd = s.get("carrinho", {}).get(str(p["id"]), 0)
    check("compra acima do estoque e bloqueada (estoque 5, carrinho %d)" % qtd, qtd == 5)

codigo = open("app.py", encoding="utf-8").read()
check("debug nao esta fixo em True no codigo", "debug=True" not in codigo)

gi = open(".gitignore", encoding="utf-8").read()
check(".gitignore cobre *.xlsx e .env", "*.xlsx" in gi and ".env" in gi)

try:
    rastreados = subprocess.run(["git", "ls-files"], capture_output=True, text=True).stdout.split("\n")
    check("pedidos.xlsx, loja.db e .env nao estao versionados",
          not any(a in ("pedidos.xlsx", "loja.db", ".env") for a in rastreados))
except Exception as e:
    print("AVISO  nao foi possivel consultar o git: %s" % e)

print("")
print("Resultado: %d de %d verificacoes OK" % (sum(resultados), len(resultados)))
shutil.rmtree(os.path.dirname(tmp), ignore_errors=True)
