# SafeWork EPIs — loja virtual de Equipamentos de Proteção Individual

Projeto de portfólio em **Python + Flask + SQLite** que une desenvolvimento web e **Segurança da Informação**. A ideia nasce da experiência com Segurança do Trabalho (EPIs, CA) e trata segurança, privacidade (LGPD) e gestão de riscos como requisitos do projeto, não como enfeite.

> **Status:** em desenvolvimento, uso local. Ainda **não** foi publicado em produção e **não** processa pagamentos.

## O que o projeto faz hoje
**Loja**
- Catálogo com foto, categoria, preço, CA, fabricante e aviso de estoque
- Busca por nome e filtro por categoria (combináveis)
- Carrinho com aumentar/diminuir quantidade, remover e "Comprar agora"
- Controle de estoque: bloqueia quantidade acima do disponível ao adicionar e ao finalizar, e baixa o estoque ao confirmar o pedido
- Finalização com nome e e-mail; pedido gravado no SQLite e também em `pedidos.xlsx`
- Integração opcional com Power Automate (webhook), desligada por padrão
- API JSON somente leitura: `/api/produtos` e `/api/produtos/<id>`

**Painel administrativo** (`/admin`)
- Login com usuário e senha (hash scrypt)
- Lista de estoque e últimos pedidos
- Cadastro e edição de produtos (nome, categoria, preço, estoque, descrição, CA, validade do CA, fabricante) com validação no servidor
- Log de auditoria das alterações de produto (usuário, IP, o que mudou)

## Tecnologias
Python 3 · Flask · Flask-WTF (CSRF) · python-dotenv · SQLite · openpyxl · requests · Jinja2 · Bootstrap 5 (via CDN) · pytest

## Arquitetura
Aplicação monolítica em Flask, com renderização no servidor.

```
.
├── app.py                  # rotas, banco de dados, validações e utilidades
├── templates/              # base, index, carrinho, sucesso, login, admin, produto_form, auditoria
├── static/                 # style.css e imagens dos produtos
├── tests/                  # testes automatizados (pytest)
├── scripts/
│   └── verificar_banco.py  # verificação do banco, somente leitura
├── docs/                   # RISCOS.md, LGPD.md, BANCO.md
├── .env.example            # nomes das variáveis (sem valores)
├── requirements.txt
└── requirements-dev.txt    # pytest
```

Arquivos gerados na execução e **fora do Git**: `.env`, `loja.db`, `pedidos.xlsx`.

Banco SQLite: tabelas `produtos`, `pedidos` e `auditoria` (detalhes e limitações em `docs/BANCO.md`).

## Instalação
```powershell
git clone https://github.com/VanderleiFulgencio/Loja-virtual-de-EPIs-com-Python-Flask-e-SQLite.git
cd Loja-virtual-de-EPIs-com-Python-Flask-e-SQLite
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
(Em Linux/macOS: `source venv/bin/activate`.)

## Configuração
Copie `.env.example` para `.env` e preencha:

| Variável | Obrigatória | Para que serve |
|---|---|---|
| `SECRET_KEY` | Sim | Assina os cookies de sessão. Gere com `python -c "import secrets; print(secrets.token_hex(32))"` |
| `ADMIN_USUARIO` | Para usar o painel | Nome de usuário do administrador |
| `ADMIN_SENHA_HASH` | Para usar o painel | Hash da senha (nunca a senha) |
| `FLASK_DEBUG` | Não | `1` liga o modo de desenvolvimento. **Nunca use em produção** |
| `COOKIE_SECURE` | Não | `1` envia cookies só por HTTPS (use em produção) |
| `POWER_AUTOMATE_URL` | Não | Endereço do webhook; vazio = integração desligada |

Gerar o hash da senha sem exibi-la na tela:
```powershell
python -c "import getpass; from werkzeug.security import generate_password_hash as g; print(g(getpass.getpass('Senha: ')))"
```
Cole o resultado depois de `ADMIN_SENHA_HASH=` (sem aspas e sem espaços). Use uma frase longa, única e guardada em gerenciador de senhas.

## Execução
```powershell
python app.py
```
Loja: <http://127.0.0.1:5000> · Painel: <http://127.0.0.1:5000/admin/login>

O banco é criado e atualizado automaticamente na primeira execução, com 8 produtos de exemplo.

## Testes
```powershell
pip install -r requirements-dev.txt
python -m pytest -v
```
Os testes usam banco e planilha **temporários**; os dados reais não são tocados. Cobrem página inicial, busca, filtros, carrinho, quantidades inválidas, finalização de pedido, injeção de SQL, XSS refletido, CSRF e neutralização de fórmulas na planilha. Um teste está marcado como `xfail` por documentar uma fragilidade conhecida (R07 em `docs/RISCOS.md`).

Verificação do banco (somente leitura, sem imprimir dados de clientes):
```powershell
python scripts/verificar_banco.py
```

## Segurança
Implementado:
- Senha do administrador com hash scrypt; credenciais fora do código (`.env`)
- Controle de acesso por decorator em todas as rotas `/admin`
- Bloqueio após 5 tentativas de login por 15 minutos (por IP, em memória)
- Cookies `HttpOnly` e `SameSite=Lax`, sessão do admin com expiração de 30 minutos, `session.clear()` no login
- Proteção CSRF em todos os formulários e logout por POST
- Consultas SQL parametrizadas; validação de entrada no servidor
- Preço e total calculados no servidor, nunca recebidos do navegador
- Neutralização de fórmulas ao gravar na planilha
- Auditoria das alterações de produto

Limitações conhecidas (acompanhadas em `docs/RISCOS.md`): bloqueio de login só em memória e por IP; logins ainda não entram na tabela de auditoria; sem limite de requisições no checkout; sem cabeçalhos CSP; Bootstrap via CDN sem SRI; banco sem tabela de itens do pedido; sem backup automático; HTTPS depende da hospedagem.

## LGPD
Dados pessoais tratados hoje: **nome e e-mail** do cliente (banco e planilha) e **IP** (auditoria e logs). Ainda **não existem**: política de privacidade, prazo de retenção definido, canal para o titular e plano de incidentes. Relatório completo em [`docs/LGPD.md`](docs/LGPD.md). Isso precisa ser resolvido antes de qualquer uso com dados reais.

## Imagens
As fotos dos produtos são ilustrativas. O registro de origem e licença de cada imagem ainda precisa ser documentado antes de uso comercial.

## Melhorias futuras
- Tabela de itens do pedido, chaves estrangeiras e transação única no checkout (`docs/BANCO.md`)
- Login do admin persistente, por usuário, registrado na auditoria; 2FA
- Consulta do CA na base oficial do Ministério do Trabalho, com bloqueio de produto com CA vencido
- Limite de requisições, cabeçalhos de segurança e SRI
- Política de privacidade, retenção e canal do titular
- Cadastro de clientes e histórico de pedidos
- Análise estática (Bandit), `pip-audit` e varredura OWASP ZAP em ambiente local, com relatórios em `docs/evidencias/`
- Publicação de demonstração com HTTPS e debug desligado

## Documentação
[`docs/RISCOS.md`](docs/RISCOS.md) · [`docs/LGPD.md`](docs/LGPD.md) · [`docs/BANCO.md`](docs/BANCO.md)

## Autor
Vanderlei Fulgêncio — estudante de Segurança da Informação, com experiência em Segurança do Trabalho.
