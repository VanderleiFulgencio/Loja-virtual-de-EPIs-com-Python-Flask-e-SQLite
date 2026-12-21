# Matriz de riscos — SafeWork EPIs

Documento de apoio ao projeto de portfólio. Baseado em **revisão manual** do código e do repositório (não é pentest).
Probabilidade (P) e Impacto (I) vão de 1 a 5 e consideram os controles **que já existem**.
**Nível = P × I**: 1–4 Baixo · 5–9 Médio · 10–14 Alto · 15–25 Crítico.

Status: **Mitigado** (controle implementado e verificável) · **Parcial** · **Aberto** · **Confirmar** (corrigido localmente, falta confirmar/publicar).

| ID | Ativo | Ameaça | Vulnerabilidade | P | I | Nível | Controles existentes | Controle recomendado | Evidência | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| R01 | Conta de administrador | Força bruta / adivinhação de senha | Bloqueio por IP guardado em memória (zera ao reiniciar; atrás de proxy todos compartilham o IP) | 3 | 4 | 12 Alto | Senha com hash scrypt; bloqueio após 5 erros por 15 min | Guardar tentativas no banco, contar por usuário e por IP, atraso progressivo, 2FA | `app.py`: `admin_login`, `ip_bloqueado` | Parcial |
| R02 | Sessão do administrador | Roubo/reuso de cookie | Cookie `Secure` desligado em ambiente local; sessão em cookie assinado, sem revogação no servidor | 2 | 4 | 8 Médio | `HttpOnly`, `SameSite=Lax`, expiração de 30 min, `session.clear()` no login | Ligar `COOKIE_SECURE=1` com HTTPS; sessão no servidor se for à produção | `app.config.update(...)` em `app.py` | Parcial |
| R03 | Servidor da aplicação | Execução remota de código via depurador | `app.run(debug=True)` fixo no código (versão local) | 3 | 5 | 15 Crítico | `FLASK_DEBUG` existe no `.env` | `debug=os.environ.get("FLASK_DEBUG") == "1"`; produção com Gunicorn e debug desligado | final do `app.py` | Confirmar |
| R04 | Segredos (`SECRET_KEY`, hash do admin) | Vazamento do `.env` | Projeto dentro do OneDrive (arquivos sincronizados na nuvem) | 3 | 4 | 12 Alto | `.env` no `.gitignore`; chave aleatória gerada com `secrets` | Mover o projeto para pasta fora do OneDrive; backup do `.env` em local separado | `.gitignore`; caminho do projeto | Aberto |
| R05 | Dados pessoais no repositório | Exposição por commit acidental | `pedidos.xlsx` fora do `.gitignore`; `loja.db` já foi versionado no primeiro commit (removido depois) | 3 | 4 | 12 Alto | `*.db` e `.env` ignorados | Adicionar `*.xlsx`; checar histórico; limpar histórico se houver dados reais | `git log --all -- loja.db pedidos.xlsx` | Parcial |
| R06 | Estoque | Venda acima do disponível (corrida entre pedidos simultâneos) | Confere e baixa em passos separados; pedido gravado antes da baixa; `rowcount` não verificado | 3 | 3 | 9 Médio | Checagem de estoque no carrinho e na finalização; `UPDATE ... AND estoque >= ?` | Transação única e conferência de `rowcount` | `finalizar`; `tests/test_loja.py` (estoque) | Parcial |
| R07 | Integridade de pedidos | Quantidade negativa vinda da sessão | Servidor não rejeita quantidade ≤ 0 no carrinho (explorável só se a `SECRET_KEY` vazar) | 1 | 4 | 4 Baixo | Sessão assinada | Validar quantidade inteira positiva em `finalizar` e `ver_carrinho` | teste `test_quantidade_negativa_na_sessao_e_recusada` (xfail) | Aberto |
| R08 | Disponibilidade da loja | Inundação de pedidos | Sem limite de requisições em `/finalizar` | 3 | 3 | 9 Médio | Validação de nome e e-mail | Flask-Limiter; confirmação de e-mail ou CAPTCHA | rota `finalizar` | Aberto |
| R09 | Qualidade dos dados | Pedidos com e-mails falsos | E-mail não é verificado | 3 | 2 | 6 Médio | Regex de e-mail, limite de tamanho | Confirmação por e-mail (quando houver envio) | `EMAIL_REGEX` | Aberto |
| R10 | Banco de dados | Injeção de SQL | — | 1 | 5 | 5 Médio | Consultas parametrizadas (`?`); testes com payloads de injeção | Manter; rodar Bandit | `tests`: `test_injecao_sql_*` | Mitigado |
| R11 | Formulários | CSRF | — | 1 | 3 | 3 Baixo | Flask-WTF `CSRFProtect`; token em todos os formulários | Manter | `tests`: `TestProtecaoCSRF` | Mitigado |
| R12 | Páginas da loja | XSS | Sem Content-Security-Policy | 2 | 3 | 6 Médio | Autoescape do Jinja; teste de texto digitado na busca | Cabeçalho CSP (Flask-Talisman) | `test_html_digitado_nao_e_executado` | Parcial |
| R13 | Cadeia de suprimentos | Biblioteca ou CDN comprometidos | Bootstrap via CDN sem SRI; dependências sem versão fixa; sem `pip-audit` | 2 | 3 | 6 Médio | — | SRI ou arquivos locais; fixar versões; `pip-audit`; Dependabot | `base.html`, `requirements.txt` | Aberto |
| R14 | Privacidade dos clientes | Descumprimento da LGPD | Sem política de privacidade, prazo de retenção definido nem canal do titular | 4 | 3 | 12 Alto | Minimização (só nome e e-mail) | Ver `docs/LGPD.md` | `docs/LGPD.md` | Aberto |
| R15 | Planilha de pedidos | Acesso indevido a dados pessoais | Cópia de nomes e e-mails fora do banco, sem controle de acesso nem retenção | 3 | 3 | 9 Médio | Neutralização de fórmulas (`_texto_seguro`) | Eliminar a planilha ou protegê-la; definir retenção | `registrar_pedido_excel` | Aberto |
| R16 | Trilha de auditoria | Ação sem rastro / log alterável | Logins só vão para o console; log no mesmo banco | 3 | 2 | 6 Médio | Auditoria das alterações de produto (usuário, IP, o que mudou) | Registrar logins na tabela; exportar logs para local separado | `registrar_auditoria`, `/admin/auditoria` | Parcial |
| R17 | Integridade do banco | Dados inconsistentes | Sem tabela de itens e sem chaves estrangeiras; preço em ponto flutuante | 3 | 3 | 9 Médio | Validação no servidor ao cadastrar produto | Ver `docs/BANCO.md` | `scripts/verificar_banco.py` | Aberto |
| R18 | Disponibilidade dos dados | Perda do `loja.db` | Sem rotina de backup | 3 | 3 | 9 Médio | — | Backup periódico e teste de restauração | — | Aberto |
| R19 | Conformidade do catálogo (SST) | Produto com CA vencido ou cancelado à venda | Sem verificação automática de validade/situação do CA | 3 | 4 | 12 Alto | Campos de CA, validade e fabricante; verificador acusa CA vencido | Consulta à base oficial do CAEPI e bloqueio automático; confirmar regra atual na NR-6 | `scripts/verificar_banco.py` | Aberto |
| R20 | Dados enviados a terceiros | Vazamento ou transferência indevida | Webhook do Power Automate (opcional) envia nome, e-mail e itens; URL é um segredo | 2 | 3 | 6 Médio | Desligado por padrão; falha não impede o pedido | Documentar como operador; guardar a URL só no `.env`; avaliar transferência internacional | `notificar_power_automate` | Parcial |

## Como esta matriz foi montada
- **Ativos**: o que precisa de proteção (contas, segredos, dados pessoais, estoque, disponibilidade).
- **Evidências**: arquivo e função do código, teste automatizado ou documento. Itens sem evidência executável estão marcados como *Aberto*.
- **Limites**: sem varredura dinâmica (OWASP ZAP), sem análise estática (Bandit) e sem `pip-audit`. Essas execuções são o próximo passo e devem gerar anexos em `docs/evidencias/`.

## Próximas ações priorizadas
1. R03, R04, R05 (correções rápidas e de maior impacto).
2. R01, R16 (login persistente e auditado).
3. R06, R07, R17 (integridade de estoque e pedidos).
4. R14, R15 (privacidade) antes de qualquer publicação com dados reais.
5. R19 (diferencial de domínio: CA oficial).
