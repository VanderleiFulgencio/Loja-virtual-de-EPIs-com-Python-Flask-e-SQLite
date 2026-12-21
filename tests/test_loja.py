"""Testes automatizados da loja SafeWork EPIs.

Rodar:  python -m pytest -v
"""
import pytest
from openpyxl import load_workbook

import app as loja
from conftest import (carrinho_da_sessao, consulta, definir_carrinho,
                      estoque_de, executar, id_produto)

NOMES = ["Capacete de Segurança", "Óculos de Proteção", "Protetor Auricular Plug",
         "Luva de Raspa", "Bota de Segurança", "Máscara PFF2", "Colete Refletivo",
         "Cinto Paraquedista"]

DADOS_OK = {"nome": "Maria Souza", "email": "MARIA@Exemplo.com"}


def html(resposta):
    return resposta.get_data(as_text=True)


def pedidos():
    return consulta("SELECT * FROM pedidos")


# ---------------------------------------------------------------- Página inicial
class TestPaginaInicial:
    def test_abre_com_sucesso(self, cliente):
        r = cliente.get("/")
        assert r.status_code == 200
        assert "SafeWork" in html(r)

    def test_lista_todos_os_produtos(self, cliente):
        pagina = html(cliente.get("/"))
        for nome in NOMES:
            assert nome in pagina

    def test_precos_em_reais(self, cliente):
        pagina = html(cliente.get("/"))
        assert "R$ 24,90" in pagina
        assert "R$ 159,90" in pagina

    def test_lista_as_categorias(self, cliente):
        pagina = html(cliente.get("/"))
        for categoria in ("Cabeça", "Olhos", "Mãos", "Pés"):
            assert categoria in pagina

    def test_api_devolve_json_com_todos_os_produtos(self, cliente):
        r = cliente.get("/api/produtos")
        assert r.status_code == 200
        assert len(r.get_json()) == 8

    def test_api_produto_inexistente_devolve_404(self, cliente):
        assert cliente.get("/api/produtos/9999").status_code == 404


# ---------------------------------------------------------------------- Pesquisa
class TestPesquisa:
    def test_encontra_pelo_nome(self, cliente):
        pagina = html(cliente.get("/", query_string={"q": "luva"}))
        assert "Luva de Raspa" in pagina
        assert "Capacete de Segurança" not in pagina

    def test_ignora_maiusculas_e_espacos(self, cliente):
        pagina = html(cliente.get("/", query_string={"q": "  LUVA  "}))
        assert "Luva de Raspa" in pagina

    def test_sem_resultado(self, cliente):
        pagina = html(cliente.get("/", query_string={"q": "produto-que-nao-existe"}))
        assert "Nenhum produto encontrado" in pagina

    def test_injecao_sql_nao_funciona(self, cliente):
        for ataque in ("' OR 1=1 --", "x'; DROP TABLE produtos; --", "\" OR \"\"=\""):
            r = cliente.get("/", query_string={"q": ataque})
            assert r.status_code == 200
            assert "Nenhum produto encontrado" in html(r)
        assert len(consulta("SELECT id FROM produtos")) == 8

    def test_html_digitado_nao_e_executado(self, cliente):
        ataque = "<script>alert(1)</script>"
        pagina = html(cliente.get("/", query_string={"q": ataque}))
        assert ataque not in pagina
        assert "&lt;script&gt;" in pagina


# ----------------------------------------------------------------------- Filtros
class TestFiltros:
    def test_filtra_por_categoria(self, cliente):
        pagina = html(cliente.get("/", query_string={"categoria": "Cabeça"}))
        assert "Capacete de Segurança" in pagina
        assert "Luva de Raspa" not in pagina

    def test_categoria_inexistente(self, cliente):
        pagina = html(cliente.get("/", query_string={"categoria": "Inexistente"}))
        assert "Nenhum produto encontrado" in pagina

    def test_categoria_e_busca_juntas(self, cliente):
        ok = html(cliente.get("/", query_string={"categoria": "Mãos", "q": "luva"}))
        assert "Luva de Raspa" in ok
        vazio = html(cliente.get("/", query_string={"categoria": "Cabeça", "q": "luva"}))
        assert "Nenhum produto encontrado" in vazio

    def test_injecao_sql_na_categoria(self, cliente):
        r = cliente.get("/", query_string={"categoria": "' OR 1=1 --"})
        assert r.status_code == 200
        assert "Nenhum produto encontrado" in html(r)

    def test_api_filtra_por_categoria(self, cliente):
        dados = cliente.get("/api/produtos", query_string={"categoria": "Pés"}).get_json()
        assert [p["nome"] for p in dados] == ["Bota de Segurança"]


# --------------------------------------------------------------------- Carrinho
class TestCarrinho:
    def test_carrinho_vazio(self, cliente):
        assert "Seu carrinho está vazio" in html(cliente.get("/carrinho"))

    def test_adicionar_produto(self, cliente):
        luva = id_produto("Luva")
        r = cliente.post(f"/adicionar/{luva}")
        assert r.status_code == 302
        assert carrinho_da_sessao(cliente) == {str(luva): 1}

    def test_adicionar_duas_vezes_soma_quantidade(self, cliente):
        luva = id_produto("Luva")
        cliente.post(f"/adicionar/{luva}")
        cliente.post(f"/adicionar/{luva}")
        assert carrinho_da_sessao(cliente)[str(luva)] == 2

    def test_carrinho_mostra_nome_e_total(self, cliente):
        luva = id_produto("Luva")
        cliente.post(f"/adicionar/{luva}")
        cliente.post(f"/adicionar/{luva}")
        pagina = html(cliente.get("/carrinho"))
        assert "Luva de Raspa" in pagina
        assert "R$ 36,00" in pagina

    def test_total_soma_produtos_diferentes(self, cliente):
        cliente.post(f"/adicionar/{id_produto('Luva')}")
        cliente.post(f"/adicionar/{id_produto('Capacete')}")
        assert "R$ 42,90" in html(cliente.get("/carrinho"))

    def test_comprar_agora_abre_o_carrinho(self, cliente):
        capacete = id_produto("Capacete")
        r = cliente.post(f"/comprar-agora/{capacete}")
        assert r.status_code == 302
        assert r.headers["Location"].endswith("/carrinho")
        assert carrinho_da_sessao(cliente) == {str(capacete): 1}

    def test_aumentar_e_diminuir_quantidade(self, cliente):
        luva = id_produto("Luva")
        cliente.post(f"/adicionar/{luva}")
        cliente.post(f"/atualizar/{luva}", data={"acao": "mais"})
        assert carrinho_da_sessao(cliente)[str(luva)] == 2
        cliente.post(f"/atualizar/{luva}", data={"acao": "menos"})
        assert carrinho_da_sessao(cliente)[str(luva)] == 1

    def test_diminuir_de_1_remove_o_item(self, cliente):
        luva = id_produto("Luva")
        cliente.post(f"/adicionar/{luva}")
        cliente.post(f"/atualizar/{luva}", data={"acao": "menos"})
        assert carrinho_da_sessao(cliente) == {}

    def test_remover_item(self, cliente):
        luva = id_produto("Luva")
        cliente.post(f"/adicionar/{luva}")
        cliente.post(f"/remover/{luva}")
        assert carrinho_da_sessao(cliente) == {}

    def test_produto_inexistente_nao_entra_no_carrinho(self, cliente):
        r = cliente.post("/adicionar/9999", follow_redirects=True)
        assert "Produto não encontrado" in html(r)
        assert carrinho_da_sessao(cliente) == {}


# ---------------------------------------------------------- Quantidades inválidas
class TestQuantidadesInvalidas:
    def test_nao_passa_do_estoque_ao_adicionar(self, cliente):
        luva = id_produto("Luva")
        executar("UPDATE produtos SET estoque = 2 WHERE id = ?", (luva,))
        for _ in range(3):
            r = cliente.post(f"/adicionar/{luva}", follow_redirects=True)
        assert carrinho_da_sessao(cliente)[str(luva)] == 2
        assert "Quantidade indisponível" in html(r)

    def test_produto_sem_estoque_nao_entra(self, cliente):
        luva = id_produto("Luva")
        executar("UPDATE produtos SET estoque = 0 WHERE id = ?", (luva,))
        cliente.post(f"/adicionar/{luva}")
        assert carrinho_da_sessao(cliente) == {}

    def test_comprar_agora_sem_estoque(self, cliente):
        luva = id_produto("Luva")
        executar("UPDATE produtos SET estoque = 0 WHERE id = ?", (luva,))
        r = cliente.post(f"/comprar-agora/{luva}", follow_redirects=True)
        assert "Quantidade indisponível" in html(r)
        assert carrinho_da_sessao(cliente) == {}

    def test_botao_mais_respeita_o_estoque(self, cliente):
        luva = id_produto("Luva")
        executar("UPDATE produtos SET estoque = 1 WHERE id = ?", (luva,))
        cliente.post(f"/adicionar/{luva}")
        r = cliente.post(f"/atualizar/{luva}", data={"acao": "mais"}, follow_redirects=True)
        assert carrinho_da_sessao(cliente)[str(luva)] == 1
        assert "Quantidade indisponível" in html(r)

    @pytest.mark.parametrize("acao", ["abc", "-5", "", "mais; DROP TABLE produtos", "MAIS"])
    def test_acao_invalida_nao_altera_quantidade(self, cliente, acao):
        luva = id_produto("Luva")
        cliente.post(f"/adicionar/{luva}")
        cliente.post(f"/atualizar/{luva}", data={"acao": acao})
        assert carrinho_da_sessao(cliente)[str(luva)] == 1
        assert len(consulta("SELECT id FROM produtos")) == 8

    def test_atualizar_item_que_nao_esta_no_carrinho(self, cliente):
        luva = id_produto("Luva")
        r = cliente.post(f"/atualizar/{luva}", data={"acao": "mais"}, follow_redirects=True)
        assert "Produto não encontrado no carrinho" in html(r)
        assert carrinho_da_sessao(cliente) == {}

    @pytest.mark.parametrize("url", ["/adicionar/-1", "/adicionar/abc",
                                     "/atualizar/-3", "/remover/xyz", "/comprar-agora/1.5"])
    def test_ids_malformados_devolvem_404(self, cliente, url):
        assert cliente.post(url, data={"acao": "mais"}).status_code == 404

    def test_finalizar_recusa_quantidade_acima_do_estoque(self, cliente):
        luva = id_produto("Luva")
        definir_carrinho(cliente, {str(luva): 999})
        r = cliente.post("/finalizar", data=DADOS_OK, follow_redirects=True)
        assert "quantidade indisponível" in html(r)
        assert pedidos() == []
        assert estoque_de(luva) == 50

    def test_finalizar_recusa_se_o_estoque_acabou_depois_de_adicionar(self, cliente):
        luva = id_produto("Luva")
        cliente.post(f"/adicionar/{luva}")
        executar("UPDATE produtos SET estoque = 0 WHERE id = ?", (luva,))
        cliente.post("/finalizar", data=DADOS_OK)
        assert pedidos() == []
        assert estoque_de(luva) == 0

    @pytest.mark.xfail(strict=False, reason=(
        "Fragilidade conhecida (RISCOS.md, R-QTD): o servidor ainda não rejeita "
        "quantidade negativa vinda da sessão. Só é explorável se a SECRET_KEY vazar."))
    def test_quantidade_negativa_na_sessao_e_recusada(self, cliente):
        luva = id_produto("Luva")
        definir_carrinho(cliente, {str(luva): -5})
        cliente.post("/finalizar", data=DADOS_OK)
        assert pedidos() == []
        assert estoque_de(luva) == 50


# ---------------------------------------------------------------------- Pedidos
class TestFinalizacaoDePedido:
    def _comprar(self, cliente, produto, vezes, dados=None):
        for _ in range(vezes):
            cliente.post(f"/adicionar/{produto}")
        return cliente.post("/finalizar", data=dados or DADOS_OK)

    def test_pedido_valido_e_registrado(self, cliente):
        luva = id_produto("Luva")
        r = self._comprar(cliente, luva, 2)
        assert r.status_code == 302
        assert "/sucesso/1" in r.headers["Location"]
        linhas = pedidos()
        assert len(linhas) == 1
        assert linhas[0]["cliente"] == "Maria Souza"
        assert linhas[0]["email"] == "maria@exemplo.com"
        assert linhas[0]["total"] == pytest.approx(36.00)

    def test_pagina_de_sucesso(self, cliente):
        self._comprar(cliente, id_produto("Luva"), 1)
        assert "Pedido nº 1" in html(cliente.get("/sucesso/1"))

    def test_baixa_o_estoque_e_limpa_o_carrinho(self, cliente):
        luva = id_produto("Luva")
        self._comprar(cliente, luva, 2)
        assert estoque_de(luva) == 48
        assert carrinho_da_sessao(cliente) == {}

    def test_estoque_dos_outros_produtos_nao_muda(self, cliente):
        capacete = id_produto("Capacete")
        self._comprar(cliente, id_produto("Luva"), 1)
        assert estoque_de(capacete) == 50

    def test_total_e_calculado_no_servidor(self, cliente):
        luva = id_produto("Luva")
        dados = dict(DADOS_OK, total="0.01", preco="0.01")
        self._comprar(cliente, luva, 1, dados)
        assert pedidos()[0]["total"] == pytest.approx(18.00)

    def test_carrinho_vazio_volta_para_a_loja(self, cliente):
        r = cliente.post("/finalizar", data=DADOS_OK)
        assert r.status_code == 302
        assert pedidos() == []

    @pytest.mark.parametrize("nome", ["", "Jo", " ab ", "x" * 101])
    def test_nome_invalido_e_recusado(self, cliente, nome):
        r = self._comprar(cliente, id_produto("Luva"), 1, {"nome": nome, "email": "a@b.com"})
        assert pedidos() == []
        assert "/carrinho" in r.headers["Location"]

    @pytest.mark.parametrize("email", ["", "semarroba", "a@b", "a b@c.com",
                                       "@c.com", "a@" + "b" * 130 + ".com"])
    def test_email_invalido_e_recusado(self, cliente, email):
        self._comprar(cliente, id_produto("Luva"), 1, {"nome": "Maria Souza", "email": email})
        assert pedidos() == []

    def test_recusa_nao_baixa_estoque(self, cliente):
        luva = id_produto("Luva")
        self._comprar(cliente, luva, 1, {"nome": "Jo", "email": "a@b.com"})
        assert estoque_de(luva) == 50

    def test_ultima_unidade_so_pode_ser_vendida_uma_vez(self, cliente):
        luva = id_produto("Luva")
        executar("UPDATE produtos SET estoque = 1 WHERE id = ?", (luva,))
        self._comprar(cliente, luva, 1)
        assert estoque_de(luva) == 0
        cliente.post(f"/adicionar/{luva}")
        assert carrinho_da_sessao(cliente) == {}
        assert len(pedidos()) == 1

    def test_planilha_recebe_o_pedido(self, cliente):
        self._comprar(cliente, id_produto("Luva"), 2)
        linhas = list(load_workbook(loja.EXCEL_PATH).active.iter_rows(values_only=True))
        assert linhas[0][0] == "pedido_id"
        assert linhas[1][4] == "Luva de Raspa" and linhas[1][5] == 2

    def test_planilha_neutraliza_formulas(self, cliente):
        self._comprar(cliente, id_produto("Luva"), 1,
                      {"nome": "=HYPERLINK(\"http://x\")", "email": "a@b.com"})
        celula = load_workbook(loja.EXCEL_PATH).active["C2"].value
        assert celula.startswith("'=")

    def test_falha_na_planilha_nao_impede_o_pedido(self, cliente, monkeypatch):
        def quebra(*a, **k):
            raise OSError("planilha aberta no Excel")
        monkeypatch.setattr(loja, "registrar_pedido_excel", quebra)
        r = self._comprar(cliente, id_produto("Luva"), 1)
        assert r.status_code == 302
        assert len(pedidos()) == 1

    def test_falha_no_power_automate_nao_impede_o_pedido(self, cliente, monkeypatch):
        def quebra(*a, **k):
            raise TimeoutError("sem rede")
        monkeypatch.setattr(loja, "notificar_power_automate", quebra)
        r = self._comprar(cliente, id_produto("Luva"), 1)
        assert r.status_code == 302
        assert len(pedidos()) == 1


# -------------------------------------------------------------------------- CSRF
class TestProtecaoCSRF:
    @pytest.mark.parametrize("url", ["/adicionar/1", "/comprar-agora/1",
                                     "/atualizar/1", "/remover/1", "/finalizar"])
    def test_post_sem_token_e_recusado(self, cliente_com_csrf, url):
        assert cliente_com_csrf.post(url, data=DADOS_OK).status_code == 400
