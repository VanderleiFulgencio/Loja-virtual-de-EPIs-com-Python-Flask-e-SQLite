"""Verificação SOMENTE LEITURA do banco da SafeWork EPIs.

Uso (na pasta do projeto, com o venv ativo):
    python scripts/verificar_banco.py            # usa loja.db
    python scripts/verificar_banco.py outro.db

- Abre o banco em modo somente leitura: não altera nem apaga nada.
- Não imprime nome nem e-mail de clientes (só números de pedido),
  então o resultado pode ser mostrado em prints.
"""
import os
import re
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

BANCO = sys.argv[1] if len(sys.argv) > 1 else "loja.db"
PLANILHA = "pedidos.xlsx"
JANELA_DUPLICADO_SEGUNDOS = 300
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
placar = {"OK": 0, "ATENÇÃO": 0, "FALHA": 0}


def registrar(nivel, texto):
    placar[nivel] += 1
    print(f"  [{nivel:<7}] {texto}")


def titulo(texto):
    print(f"\n== {texto} ==")


def ids(linhas):
    return ", ".join(str(l[0]) for l in linhas[:15]) + (" ..." if len(linhas) > 15 else "")


if not Path(BANCO).exists():
    sys.exit(f"Banco '{BANCO}' não encontrado. Rode o script na pasta do projeto.")

db = sqlite3.connect(Path(BANCO).resolve().as_uri() + "?mode=ro", uri=True)
db.row_factory = sqlite3.Row


def tabela_existe(nome):
    return db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (nome,)).fetchone() is not None


def colunas(nome):
    return [r["name"] for r in db.execute(f"PRAGMA table_info({nome})")]


# ------------------------------------------------------------------ 1. Estrutura
titulo("1. Integridade e estrutura")
resp = db.execute("PRAGMA integrity_check").fetchone()[0]
registrar("OK" if resp == "ok" else "FALHA", f"Integridade física do arquivo SQLite: {resp}")

problemas_fk = db.execute("PRAGMA foreign_key_check").fetchall()
registrar("OK" if not problemas_fk else "FALHA", f"Violações de chave estrangeira: {len(problemas_fk)}")

esperadas = {
    "produtos": ["id", "nome", "categoria", "preco", "descricao", "estoque", "ca", "validade_ca", "fabricante"],
    "pedidos": ["id", "cliente", "email", "total", "criado_em"],
}
for tabela, cols in esperadas.items():
    if not tabela_existe(tabela):
        registrar("FALHA", f"Tabela '{tabela}' não existe")
        continue
    faltando = [c for c in cols if c not in colunas(tabela)]
    registrar("OK" if not faltando else "FALHA",
              f"Tabela '{tabela}' com as colunas esperadas" if not faltando else f"Tabela '{tabela}' sem colunas: {faltando}")

registrar("OK" if tabela_existe("auditoria") else "ATENÇÃO",
          "Tabela 'auditoria' presente" if tabela_existe("auditoria")
          else "Tabela 'auditoria' ainda não criada (nasce na primeira ação do painel)")

# --------------------------------------------------------------- 2. Relacionamentos
titulo("2. Relacionamentos")
if tabela_existe("itens_pedido"):
    registrar("OK", "Tabela 'itens_pedido' existe (liga pedidos a produtos)")
else:
    registrar("ATENÇÃO", "Não há tabela de itens: o pedido guarda só o total, sem registrar o que foi comprado")
tem_fk = any(db.execute(f"PRAGMA foreign_key_list({t['name']})").fetchall()
             for t in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"))
registrar("OK" if tem_fk else "ATENÇÃO",
          "Há chaves estrangeiras declaradas" if tem_fk else "Nenhum relacionamento (FOREIGN KEY) declarado entre as tabelas")

# ------------------------------------------------------------------- 3. Produtos
titulo("3. Produtos e controle de estoque")
if tabela_existe("produtos"):
    total = db.execute("SELECT COUNT(*) FROM produtos").fetchone()[0]
    registrar("OK" if total else "ATENÇÃO", f"{total} produto(s) cadastrado(s)")

    def checar(descricao, sql, nivel="FALHA"):
        achados = db.execute(sql).fetchall()
        if achados:
            registrar(nivel, f"{descricao}: {len(achados)} (ids: {ids(achados)})")
        else:
            registrar("OK", f"{descricao}: nenhum")

    checar("Estoque negativo ou vazio", "SELECT id FROM produtos WHERE estoque IS NULL OR estoque < 0")
    checar("Preço zerado, negativo ou nulo", "SELECT id FROM produtos WHERE preco IS NULL OR preco <= 0")
    checar("Nome ou categoria vazios", "SELECT id FROM produtos WHERE TRIM(COALESCE(nome,''))='' OR TRIM(COALESCE(categoria,''))=''")
    checar("Nomes duplicados (ignorando maiúsculas)",
           "SELECT MIN(id) FROM produtos GROUP BY LOWER(TRIM(nome)) HAVING COUNT(*) > 1", "ATENÇÃO")
    checar("CA com formato inválido (esperado: só números, até 6 dígitos)",
           "SELECT id FROM produtos WHERE ca IS NOT NULL AND ca <> '' AND ca GLOB '*[^0-9]*'")
    checar("CA com mais de 6 dígitos", "SELECT id FROM produtos WHERE ca IS NOT NULL AND LENGTH(ca) > 6")
    checar("CA informado sem validade", "SELECT id FROM produtos WHERE ca IS NOT NULL AND ca <> '' AND (validade_ca IS NULL OR validade_ca = '')", "ATENÇÃO")
    hoje = datetime.now().strftime("%Y-%m-%d")
    checar("CA com validade vencida e produto ainda à venda",
           f"SELECT id FROM produtos WHERE validade_ca IS NOT NULL AND validade_ca <> '' AND validade_ca < '{hoje}' AND estoque > 0")
    esgotados = db.execute("SELECT id FROM produtos WHERE estoque = 0").fetchall()
    baixos = db.execute("SELECT id FROM produtos WHERE estoque BETWEEN 1 AND 10").fetchall()
    registrar("ATENÇÃO" if esgotados or baixos else "OK",
              f"Esgotados: {len(esgotados)} | Estoque baixo (1 a 10): {len(baixos)}")

# -------------------------------------------------------------------- 4. Pedidos
titulo("4. Pedidos")
pedidos = []
if tabela_existe("pedidos"):
    pedidos = db.execute("SELECT id, cliente, email, total, criado_em FROM pedidos ORDER BY criado_em, id").fetchall()
    registrar("OK" if pedidos else "ATENÇÃO", f"{len(pedidos)} pedido(s) registrado(s)")
    ruins = [p for p in pedidos if p["total"] is None or p["total"] <= 0]
    registrar("FALHA" if ruins else "OK", f"Pedidos com total zerado ou negativo: {len(ruins)} (ids: {ids([[p['id']] for p in ruins])})" if ruins else "Pedidos com total zerado ou negativo: nenhum")
    emails_ruins = [p for p in pedidos if not EMAIL.match(p["email"] or "")]
    registrar("FALHA" if emails_ruins else "OK", f"Pedidos com e-mail em formato inválido: {len(emails_ruins)}" + (f" (ids: {ids([[p['id']] for p in emails_ruins])})" if emails_ruins else ""))
    nomes_ruins = [p for p in pedidos if len((p["cliente"] or "").strip()) < 3]
    registrar("FALHA" if nomes_ruins else "OK", f"Pedidos com nome curto demais: {len(nomes_ruins)}")

    suspeitos = []
    por_chave = {}
    for p in pedidos:
        por_chave.setdefault(((p["email"] or "").lower(), round(p["total"] or 0, 2)), []).append(p)
    for lista in por_chave.values():
        for a, b in zip(lista, lista[1:]):
            try:
                d = (datetime.fromisoformat(b["criado_em"]) - datetime.fromisoformat(a["criado_em"])).total_seconds()
            except (TypeError, ValueError):
                continue
            if d <= JANELA_DUPLICADO_SEGUNDOS:
                suspeitos.append((a["id"], b["id"]))
    if suspeitos:
        registrar("ATENÇÃO", f"Possíveis pedidos duplicados (mesmo e-mail e total em até {JANELA_DUPLICADO_SEGUNDOS//60} min): "
                  + "; ".join(f"#{a} e #{b}" for a, b in suspeitos[:10]))
    else:
        registrar("OK", f"Pedidos duplicados (mesmo e-mail e total em até {JANELA_DUPLICADO_SEGUNDOS//60} min): nenhum")

# --------------------------------------------------------------- 5. Planilha x banco
titulo("5. Conferência com a planilha de pedidos")
if Path(PLANILHA).exists():
    try:
        from openpyxl import load_workbook
        ws = load_workbook(PLANILHA, read_only=True).active
        da_planilha = {int(l[0]) for l in ws.iter_rows(min_row=2, values_only=True) if l and str(l[0]).isdigit()}
        do_banco = {p["id"] for p in pedidos}
        so_planilha = sorted(da_planilha - do_banco)
        so_banco = sorted(do_banco - da_planilha)
        registrar("FALHA" if so_planilha else "OK", f"Pedidos só na planilha (não existem no banco): {len(so_planilha)}")
        registrar("ATENÇÃO" if so_banco else "OK", f"Pedidos só no banco (planilha falhou ou é anterior a ela): {len(so_banco)} (ids: {ids([[i] for i in so_banco])})" if so_banco else "Pedidos só no banco: nenhum")
        registrar("ATENÇÃO", "A planilha contém nomes e e-mails fora do banco: proteja o arquivo e mantenha *.xlsx no .gitignore")
    except Exception as erro:
        registrar("ATENÇÃO", f"Não foi possível ler a planilha ({erro.__class__.__name__}). Feche o Excel e tente de novo")
else:
    registrar("OK", "Planilha pedidos.xlsx não encontrada nesta pasta (nada a conferir)")

# ------------------------------------------------------------------- 6. Auditoria
titulo("6. Auditoria")
if tabela_existe("auditoria"):
    n = db.execute("SELECT COUNT(*) FROM auditoria").fetchone()[0]
    registrar("OK", f"{n} registro(s) de auditoria")
    sem_acao = db.execute("SELECT id FROM auditoria WHERE acao IS NULL OR acao = ''").fetchall()
    registrar("FALHA" if sem_acao else "OK", f"Registros sem ação: {len(sem_acao)}")
    acoes = {r[0] for r in db.execute("SELECT DISTINCT acao FROM auditoria")}
    registrar("ATENÇÃO" if not any(a.startswith("login") for a in acoes) else "OK",
              "Logins ainda não são registrados na auditoria" if not any(a.startswith("login") for a in acoes) else "Logins registrados na auditoria")
else:
    registrar("ATENÇÃO", "Sem tabela de auditoria para conferir")

print("\n" + "=" * 46)
print(f"Resumo: {placar['OK']} OK | {placar['ATENÇÃO']} atenção | {placar['FALHA']} falha(s)")
print("Nada foi alterado no banco (modo somente leitura).")
db.close()
sys.exit(1 if placar["FALHA"] else 0)
