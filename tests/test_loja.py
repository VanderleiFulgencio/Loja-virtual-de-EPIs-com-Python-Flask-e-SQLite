
import sqlite3
import pytest
import app as loja

@pytest.fixture
def client(tmp_path, monkeypatch):
    banco = tmp_path / "teste.db"

    monkeypatch.setattr(loja, "DATABASE", str(banco))

    loja.app.config.update(
        TESTING=True,
        WTF_CSRF_ENABLED=False,
        SECRET_KEY="chave-exclusiva-de-testes"
    )

    loja.init_db()

    with loja.app.test_client() as client:
        yield client

def test_pagina_inicial(client):
    resposta = client.get("/")
    assert resposta.status_code == 200

def test_filtro_categoria(client):
    resposta = client.get("/?categoria=Cabeca")
    assert resposta.status_code == 200

def test_pesquisa_produtos(client):
    resposta = client.get("/?q=capacete")

    assert resposta.status_code == 200
    assert b"Capacete" in resposta.data
    assert b"Oculos de Protecao" not in resposta.data

def test_visualizar_carrinho(client):
    resposta = client.get("/carrinho")
    assert resposta.status_code == 200

def test_adicionar_produto(client):
    resposta = client.post("/adicionar/1")
    assert resposta.status_code == 302

    with client.session_transaction() as sessao:
        assert sessao["carrinho"]["1"] == 1

@pytest.mark.xfail(
    strict=True,
    reason="Carrinho ainda nao valida quantidades negativas"
)
def test_quantidade_negativa(client):
    with client.session_transaction() as sessao:
        sessao["carrinho"] = {"1": -5}

    resposta = client.post(
        "/finalizar",
        data={
            "nome": "Cliente Teste",
            "email": "teste@example.com"
        }
    )

    conexao = sqlite3.connect(loja.DATABASE)
    quantidade = conexao.execute(
        "SELECT COUNT(*) FROM pedidos"
    ).fetchone()[0]
    conexao.close()

    assert quantidade == 0

def test_finalizar_pedido(client):
    with client.session_transaction() as sessao:
        sessao["carrinho"] = {"1": 1}

    resposta = client.post(
        "/finalizar",
        data={
            "nome": "Cliente Teste",
            "email": "teste@example.com"
        }
    )

    assert resposta.status_code == 302

    conexao = sqlite3.connect(loja.DATABASE)
    pedido = conexao.execute(
        "SELECT cliente, email, total FROM pedidos"
    ).fetchone()
    conexao.close()

    assert pedido is not None
    assert pedido[0] == "Cliente Teste"
    assert pedido[2] > 0

def test_email_invalido(client):
    with client.session_transaction() as sessao:
        sessao["carrinho"] = {"1": 1}

    client.post(
        "/finalizar",
        data={
            "nome": "Cliente Teste",
            "email": "email-invalido"
        }
    )

    conexao = sqlite3.connect(loja.DATABASE)
    quantidade = conexao.execute(
        "SELECT COUNT(*) FROM pedidos"
    ).fetchone()[0]
    conexao.close()

    assert quantidade == 0