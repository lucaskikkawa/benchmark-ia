# 03 - Migração Modular de Esquema de Pedidos de Restaurante (SQLite)

Entregue 01_esquema_v2.sql, 02_migrar_dados.sql, 03_triggers_integridade.sql e 04_views_relatorio.sql. O runner executa cada etapa em ordem via executescript com foreign_keys=ON no SQLite 3.46. As etapas 1, 3 e 4 são idempotentes. Preserve esquema_v1.sql e use os dados de exemplo fornecidos.

## Etapa 1 — `01_esquema_v2.sql` (DDL v2)

IDs são INTEGER PRIMARY KEY AUTOINCREMENT, exceto itens_pedido.id (INTEGER PRIMARY KEY sem autoincremento, preserva pedidos_v1.id). Todos os campos são NOT NULL, exceto telefone.

- clientes: nome TEXT não branco, telefone TEXT opcional de 8–13 dígitos ASCII, índice único (nome, COALESCE(telefone,'')).
- itens_cardapio: nome TEXT único não branco, categoria TEXT não branca, preco_atual_centavos INTEGER >=0.
- pedidos: codigo TEXT único não branco, cliente_id INTEGER referencia clientes(id) com RESTRICT e índice. status TEXT em aberto/em_preparo/entregue/cancelado, criado_em TEXT com CHECK de 19 caracteres YYYY-MM-DD HH:MM:SS, hora 00..23 e datetime(criado_em) IS criado_em. total_centavos INTEGER >=0.
- itens_pedido: pedido_id INTEGER referencia pedidos(id) com CASCADE, item_cardapio_id INTEGER referencia itens_cardapio(id) com RESTRICT. Ambos indexados. quantidade INTEGER >0, preco_unitario_centavos INTEGER >=0.

## Etapa 2 — `02_migrar_dados.sql` (Migração Atômica v1 → v2)

Com as tabelas prontas e sem triggers, migre em uma transação BEGIN TRANSACTION/COMMIT. Evite operações correlacionadas quadráticas.

- TRIM em cliente_nome, prato_nome, categoria, criado_em, sem vazio. codigo_pedido usa UPPER(TRIM(...)) ASCII. Data segue CHECK de pedidos. Telefone perde espaço, hífen, parênteses, ponto e +. Vazio vira NULL. Remova prefixo 55 somente se tiver 12 ou 13 dígitos. Resultado não nulo tem 8–13 dígitos ASCII.
- Preço: remova espaços e prefixo R$/r$ opcional. Vírgula única autoriza pontos de milhar antes dela; sem vírgula, apenas um ponto decimal. Até duas casas. Não negativo e numérico. Converta para INTEGER int64 sem REAL, preservando centavos acima de 2**53.
- Status por LOWER/TRIM e equivalências novo→aberto, preparando→em_preparo, finalizado→entregue; preserve status v2. Qualquer linha inválida, inclusive quantidade <=0, deve levantar sqlite3.IntegrityError; rollback preserva v1 e v2 vazio.
- Clientes são pares normalizados distintos. Cardápio escolhe categoria e preço da última ocorrência por criado_em aparado DESC, id DESC. Pedido por código mantém menor criado_em, status na precedência cancelado > entregue > em_preparo > aberto e cliente da linha com (telefone não nulo, criado_em,id) decrescentes. Total soma quantidade×preço. Copie cada item com ID e preço originais normalizados. Remova pedidos_v1 antes do commit.

## Etapa 3 — `03_triggers_integridade.sql` (Triggers Pós-Migração)

Crie de forma idempotente os triggers abaixo sobre `pedidos` e `itens_pedido`:

- **Máquina de estados de `pedidos.status`** (`BEFORE UPDATE OF status ON pedidos`): permita somente `OLD.status = NEW.status`, `'aberto'` → `('em_preparo', 'cancelado')` e `'em_preparo'` → `('entregue', 'cancelado')`. Qualquer outra transição (incluindo saída de `'entregue'` ou `'cancelado'`) deve abortar com `RAISE(ABORT, ...)`.
- **Imutabilidade de itens finalizados/cancelados**: triggers `BEFORE INSERT`, `BEFORE UPDATE` e `BEFORE DELETE` em `itens_pedido` devem abortar com `RAISE(ABORT, ...)` se o pedido referenciado (`NEW.pedido_id` e/ou `OLD.pedido_id`) existir em `pedidos` com `status IN ('entregue', 'cancelado')`. (Ao apagar o pedido em `DELETE FROM pedidos`, `ON DELETE CASCADE` continua permitido porque o registro pai já foi removido antes do cascade.)
- **Sincronização de `pedidos.total_centavos`**: triggers `AFTER INSERT`, `AFTER UPDATE` (recalculando `NEW.pedido_id` e também `OLD.pedido_id` quando `OLD.pedido_id <> NEW.pedido_id`) e `AFTER DELETE` (zerando para `0` se sem itens) em `itens_pedido`.

## Etapa 4 — `04_views_relatorio.sql` (Views de Relatório)

Crie de forma idempotente as duas views abaixo (aritmética inteira 64-bit sem `REAL`; arredondamento **meio-para-cima / half-up** definido por `(soma / n) + CASE WHEN (soma % n) * 2 >= n THEN 1 ELSE 0 END` quando `n > 0`, e `0` quando `n = 0`):

1. **`vw_resumo_pedidos`** — exatamente **9 colunas**, nesta ordem e nomes:
   `codigo_pedido`, `cliente_nome`, `cliente_telefone`, `status`, `criado_em`, `qtd_itens` (soma de `quantidade`, `0` se sem itens), `qtd_linhas` (linhas em `itens_pedido`, `0` se sem itens), `total_centavos`, `preco_medio_item_centavos` (média inteira half-up de `total_centavos / qtd_itens`).

2. **`vw_relatorio_clientes`** — exatamente **7 colunas**, nesta ordem e nomes (incluindo todos os clientes cadastrados em `clientes`, mesmo sem pedidos):
   `cliente_id`, `cliente_nome`, `cliente_telefone`, `qtd_pedidos` (total de pedidos do cliente), `qtd_pedidos_cancelados` (pedidos do cliente com `status = 'cancelado'`), `total_gasto_centavos` (soma de `pedidos.total_centavos` apenas dos pedidos com `status <> 'cancelado'`, ou `0`), `ticket_medio_centavos` (média inteira half-up de `total_gasto_centavos` dividido pela quantidade de pedidos com `status <> 'cancelado'`, ou `0` se não houver pedidos não cancelados).
