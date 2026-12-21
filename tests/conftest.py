"""Configuração dos testes da SafeWork EPIs.

Cada teste usa um banco SQLite e uma planilha TEMPORÁRIOS.
O loja.db e o pedidos.xlsx reais nunca são tocados.
"""
import os
import sqlite3

import pytest

# Precisam ser definidos ANTES de importar o app.
os.environ["SECRET_KEY"] = "chave-somente-para-testes-" + "x" * 40
os.environ["POWER_AUTOMATE_URL"] = ""   # nunca chamar serviço externo
os.environ["COOKIE_SECURE"] = "0"       # o cliente de teste usa http

import app as loja  # noqa: E402


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    monkeypatch.setattr(loja, "DATABASE", str(tmp_path / "teste.db"))
    monkeypatch.setattr(loja, "EXCEL_PATH", str(tmp_path / "pedidos_teste.xlsx"))
    loja.init_db()
    monkeypatch.setitem(loja.app.config, "TESTING", True)
    monkeypatch.setitem(loja.app.config, "WTF_CSRF_ENABLED", False)
    with loja.app.test_client() as c:
        yield c


@pytest.fixture
def cliente_com_csrf(tmp_path, monkeypatch):
    monkeypatch.setattr(loja, "DATABASE", str(tmp_path / "teste.db"))
    monkeypatch.setattr(loja, "EXCEL_PATH", str(tmp_path / "pedidos_teste.xlsx"))
    loja.init_db()
    monkeypatch.setitem(loja.app.config, "TESTING", True)
    monkeypatch.setitem(loja.app.config, "WTF_CSRF_ENABLED", True)
    with loja.app.test_client() as c:
        yield c


def consulta(sql, params=()):
    db = sqlite3.connect(loja.DATABASE)
    db.row_factory = sqlite3.Row
    linhas = db.execute(sql, params).fetchall()
    db.close()
    return linhas


def executar(sql, params=()):
    db = sqlite3.connect(loja.DATABASE)
    db.execute(sql, params)
    db.commit()
    db.close()


def id_produto(trecho_do_nome):
    return consulta("SELECT id FROM produtos WHERE nome LIKE ?", (f"%{trecho_do_nome}%",))[0]["id"]


def estoque_de(produto_id):
    return consulta("SELECT estoque FROM produtos WHERE id = ?", (produto_id,))[0]["estoque"]


def carrinho_da_sessao(c):
    with c.session_transaction() as s:
        return dict(s.get("carrinho", {}))


def definir_carrinho(c, conteudo):
    with c.session_transaction() as s:
        s["carrinho"] = conteudo
