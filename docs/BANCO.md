# Análise do banco de dados SQLite — SafeWork EPIs

Escopo: **estrutura** do banco (`loja.db`) conforme o código. Os **dados** são conferidos pelo script somente leitura `scripts/verificar_banco.py`, que não altera nada e não imprime nome nem e-mail de clientes.

```powershell
python scripts/verificar_banco.py
```

## 1. Estrutura atual
| Tabela | Colunas |
|---|---|
| `produtos` | id, nome, categoria, preco (REAL), descricao, estoque, ca, validade_ca, fabricante |
| `pedidos` | id, cliente, email, total (REAL), criado_em |
| `auditoria` | id, criado_em, usuario, ip, acao, detalhe (criada na primeira ação do painel) |

## 2. Achados estruturais
| # | Achado | Consequência | Gravidade |
|---|---|---|---|
| 1 | **Não existe tabela de itens do pedido**. O pedido guarda só o total; o que foi comprado fica apenas na planilha `pedidos.xlsx` | Não dá para reconstruir um pedido, conciliar estoque com vendas nem corrigir a planilha a partir do banco | Alta |
| 2 | **Nenhuma chave estrangeira** entre as tabelas | O banco não impede referências inválidas | Média |
| 3 | O pedido é gravado **antes** da baixa de estoque, sem checar se a baixa ocorreu | Possível venda acima do estoque em compras simultâneas | Média |
| 4 | `preco` e `total` em `REAL` (ponto flutuante) | Erros de arredondamento acumulam | Baixa |
| 5 | Sem restrições `CHECK` (estoque ≥ 0, preço > 0) no próprio banco; valem só as validações do Python | Um erro no código ou acesso direto grava dado inválido | Média |
| 6 | Sem índices além das chaves primárias | Sem impacto hoje; lento com volume | Baixa |
| 7 | Sem coluna de status no pedido | Não há acompanhamento (pago, enviado, cancelado) | Baixa |
| 8 | Produtos sem campo `ativo` | Para tirar um produto da loja é preciso apagá-lo, o que perde histórico | Média |
| 9 | Auditoria no mesmo arquivo do banco | Quem altera o banco altera o log | Baixa |

## 3. Melhorias **sem apagar nenhum dado**
Todas são aditivas: criam tabelas, colunas, índices ou gatilhos novos. **Faça backup antes**:

```powershell
Copy-Item loja.db "loja_backup_$(Get-Date -Format yyyyMMdd_HHmm).db"
```

```sql
-- 1) Itens do pedido (tabela nova)
CREATE TABLE IF NOT EXISTS itens_pedido (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  pedido_id INTEGER NOT NULL REFERENCES pedidos(id),
  produto_id INTEGER NOT NULL REFERENCES produtos(id),
  quantidade INTEGER NOT NULL CHECK (quantidade > 0),
  preco_unitario REAL NOT NULL CHECK (preco_unitario >= 0)
);

-- 2) Colunas novas com valor padrão (linhas existentes continuam válidas)
ALTER TABLE pedidos  ADD COLUMN status TEXT NOT NULL DEFAULT 'recebido';
ALTER TABLE produtos ADD COLUMN ativo  INTEGER NOT NULL DEFAULT 1;

-- 3) Índices (não alteram dados)
CREATE INDEX IF NOT EXISTS idx_itens_pedido    ON itens_pedido(pedido_id);
CREATE INDEX IF NOT EXISTS idx_itens_produto   ON itens_pedido(produto_id);
CREATE INDEX IF NOT EXISTS idx_pedidos_email   ON pedidos(email);
CREATE INDEX IF NOT EXISTS idx_pedidos_criado  ON pedidos(criado_em);
CREATE INDEX IF NOT EXISTS idx_produtos_categ  ON produtos(categoria);

-- 4) Gatilhos: o banco passa a recusar estoque negativo e preço inválido
CREATE TRIGGER IF NOT EXISTS trg_estoque_nao_negativo
BEFORE UPDATE OF estoque ON produtos
WHEN NEW.estoque < 0
BEGIN SELECT RAISE(ABORT, 'estoque nao pode ser negativo'); END;

CREATE TRIGGER IF NOT EXISTS trg_preco_positivo
BEFORE UPDATE OF preco ON produtos
WHEN NEW.preco <= 0
BEGIN SELECT RAISE(ABORT, 'preco deve ser maior que zero'); END;
```

Observações:
- O `ALTER TABLE ... ADD COLUMN` roda **uma vez** (repetir dá erro de coluna duplicada). No código, siga o padrão que já existe em `init_db()`: consultar `PRAGMA table_info` antes.
- Para o SQLite **respeitar** chaves estrangeiras, cada conexão precisa de `PRAGMA foreign_keys = ON` (em `get_db()`).
- Depois de criar `itens_pedido`, a rota `finalizar` deve gravar as linhas dentro da **mesma transação** do pedido e da baixa de estoque, conferindo `rowcount` de cada `UPDATE`. Se alguma baixa falhar, desfazer tudo (`rollback`).
- Pedidos antigos continuam sem itens no banco; os itens deles existem na planilha e podem ser migrados em uma etapa separada, associando o nome do produto ao id.
- Trocar `REAL` por centavos inteiros exige coluna nova (`preco_centavos`) e migração; fica como melhoria futura.
- Adicionar `CHECK` a tabelas existentes exigiria recriá-las; os gatilhos acima dão proteção equivalente sem esse risco.

## 4. Rotinas recomendadas
1. Rodar `scripts/verificar_banco.py` antes de cada release e guardar o resultado em `docs/evidencias/`.
2. Backup periódico do `loja.db` em local fora da pasta do projeto, com teste de restauração.
3. Quando houver mais de um acesso simultâneo real, avaliar `PRAGMA journal_mode=WAL` ou migrar para PostgreSQL.
