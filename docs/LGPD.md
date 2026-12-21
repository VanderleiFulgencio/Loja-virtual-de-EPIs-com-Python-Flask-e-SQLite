# Relatório de adequação à LGPD — SafeWork EPIs

> **Aviso:** exercício técnico de adequação feito para o projeto de portfólio. **Não é parecer jurídico.**
> Antes de operar uma loja real, as decisões abaixo (bases legais, prazos, textos) devem ser validadas por profissional de direito ou encarregado de dados.
> Referências: Lei nº 13.709/2018 (LGPD). Confira sempre o texto vigente.

**Situação atual do projeto:** aplicação de estudo, sem vendas reais, rodando localmente. Se for publicada ou passar a vender, tudo abaixo passa a valer integralmente.

## 1. Inventário de dados pessoais

| Dado | Onde fica | Finalidade | Base legal sugerida | Quem acessa | Retenção hoje |
|---|---|---|---|---|---|
| Nome do cliente | `pedidos.cliente` (banco) e `pedidos.xlsx` | Identificar e processar o pedido | Execução de contrato ou de procedimentos preliminares (art. 7º, V) | Administrador | Não definida |
| E-mail do cliente | `pedidos.email` (banco) e `pedidos.xlsx` | Contato sobre o pedido | Execução de contrato (art. 7º, V) | Administrador | Não definida |
| Itens e valores do pedido | Planilha (itens) e banco (total) | Cumprir o pedido; controle de estoque | Execução de contrato | Administrador | Não definida |
| Endereço IP | Tabela `auditoria` e log do servidor (tentativas de login) | Segurança e rastreabilidade das ações administrativas | Legítimo interesse (art. 7º, IX), com registro da avaliação de necessidade e impacto | Administrador | Não definida |
| Cookie de sessão (carrinho e login do admin) | Navegador do usuário | Funcionamento essencial do site | Cookie estritamente necessário (avaliar com o jurídico se exige aviso) | Próprio usuário | Duração da sessão (admin: 30 min) |
| Usuário e hash de senha do administrador | `.env` | Autenticação | Legítimo interesse / segurança | Quem tem acesso ao servidor | Enquanto a conta existir |

**Não coletados hoje:** CPF, endereço de entrega, telefone, dados de pagamento, dados sensíveis (art. 5º, II). Se entrega e pagamento forem adicionados, este inventário precisa ser refeito.

## 2. Avaliação pelos princípios do art. 6º

| Princípio | Situação | Observação |
|---|---|---|
| Finalidade | Parcial | Finalidades claras no código, mas não comunicadas ao cliente |
| Adequação | Atende | Dados coletados compatíveis com a finalidade |
| Necessidade | Atende | Só nome e e-mail |
| Livre acesso | Não atende | Não há canal nem procedimento para o titular consultar seus dados |
| Qualidade dos dados | Parcial | Validação de nome e e-mail; sem procedimento de correção |
| Transparência | Não atende | Sem política de privacidade nem aviso no checkout |
| Segurança | Parcial | Ver seção 5 |
| Prevenção | Parcial | Auditoria e testes; sem plano de incidentes |
| Não discriminação | Não se aplica | Sem decisões automatizadas sobre pessoas |
| Responsabilização | Parcial | Este relatório e a matriz de riscos são o início |

## 3. Direitos do titular (art. 18)
Hoje **não existe canal nem rotina** para atender: confirmação e acesso aos dados, correção, anonimização/eliminação, portabilidade, informação sobre compartilhamento e revogação (quando houver consentimento).

**Proposta mínima:** e-mail de contato publicado no site e procedimento interno documentado (localizar pedidos pelo e-mail, exportar, corrigir ou eliminar, registrar o atendimento na auditoria). A eliminação deve considerar obrigações legais de guarda (seção 4).

## 4. Retenção (proposta, a validar)
| Dado | Proposta |
|---|---|
| Dados de teste (portfólio) | Eliminar antes de publicar ou usar dados fictícios |
| Pedidos reais | Pelo prazo exigido por obrigações fiscais/contábeis e pela prescrição aplicáveis ao negócio. **Confirmar com contador/jurídico**; depois eliminar ou anonimizar |
| Auditoria e logs com IP | Prazo definido e curto (por exemplo 6 a 12 meses), verificando se a guarda de registros de acesso do Marco Civil da Internet se aplica |
| `pedidos.xlsx` | Preferir não manter; se mantido, mesmo prazo do banco e acesso restrito |

## 5. Medidas de segurança (art. 46)
| Medida | Situação |
|---|---|
| Senha de administrador com hash (scrypt) | Implementada |
| Controle de acesso às rotas administrativas | Implementada |
| Bloqueio por tentativas de login | Implementada (limitada: ver R01) |
| CSRF, SQL parametrizado, validação no servidor | Implementadas, com testes |
| Cookies `HttpOnly` e `SameSite`, expiração de sessão | Implementadas |
| Trilha de auditoria das alterações de produto | Implementada; logins ainda não entram na tabela |
| HTTPS | Não aplicável localmente; obrigatório antes de publicar |
| Criptografia do banco / dos arquivos | Não implementada |
| Backup e teste de restauração | Não implementado |
| Projeto fora de pasta sincronizada na nuvem | Pendente (R04) |

## 6. Compartilhamento e operadores
- **Power Automate (opcional, desligado por padrão):** se ativado, envia nome, e-mail e itens a um serviço de terceiro. Deve ser tratado como operador, com contrato adequado e avaliação de **transferência internacional** (art. 33).
- **Hospedagem futura:** o provedor também será operador. Verificar localização dos servidores e cláusulas.

## 7. Incidentes (art. 48)
Não há plano. **Proposta:** (1) detectar e conter; (2) avaliar o risco aos titulares; (3) se houver risco ou dano relevante, comunicar a ANPD e os titulares em prazo razoável; (4) registrar a decisão e as ações corretivas.

## 8. Encarregado (art. 41)
Verificar o regime aplicável a agentes de tratamento de pequeno porte (Resolução CD/ANPD nº 2/2022): pode haver flexibilização da indicação do encarregado, mas é preciso manter **canal de comunicação** com os titulares.

## 9. Política de privacidade (tópicos mínimos)
Quem somos e contato · dados coletados · finalidades e bases legais · com quem compartilhamos · por quanto tempo guardamos · direitos do titular e como exercê-los · medidas de segurança · cookies · atualizações do texto. O texto final deve ser revisado por profissional habilitado.

## 10. Plano de adequação
| Prioridade | Ação | Resolve |
|---|---|---|
| 1 | Eliminar dados de teste reais e manter `*.xlsx` fora do Git | R05, R15 |
| 2 | Aviso de privacidade no checkout + página de política | Transparência |
| 3 | Definir retenção e rotina de eliminação | Necessidade, art. 15 e 16 |
| 4 | Canal do titular e procedimento documentado | Art. 18 |
| 5 | Registrar logins na auditoria; definir prazo de retenção dos logs | Segurança, R16 |
| 6 | Plano de resposta a incidentes (uma página) | Art. 48 |
| 7 | Documentar operadores (hospedagem, Power Automate) | Art. 39 e 33 |

## 11. Resultado
**Adequação atual: inicial.** A parte técnica (minimização, controle de acesso, validação, auditoria) está acima do básico. A parte documental e de direitos do titular (política, retenção, canal, incidentes) ainda não existe e é a que falta para operar com dados reais.
