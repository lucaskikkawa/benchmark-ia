# Classifique clientes por receita mensal

Escreva uma única consulta em `relatorio.sql` para SQLite. Use as tabelas abaixo.

```sql
CREATE TABLE clientes (id INTEGER PRIMARY KEY, nome TEXT NOT NULL);
CREATE TABLE pedidos (id INTEGER PRIMARY KEY, cliente_id INTEGER NOT NULL REFERENCES clientes(id),
                      criado_em TEXT NOT NULL, status TEXT NOT NULL);
CREATE TABLE itens_pedido (pedido_id INTEGER NOT NULL REFERENCES pedidos(id),
                           quantidade INTEGER NOT NULL, preco_centavos INTEGER NOT NULL);
```

`criado_em` é uma data válida no formato `AAAA-MM-DD`. Apenas pedidos de status `pago` entram no relatório. A receita de um pedido é a soma de `quantidade * preco_centavos` de seus itens. Pedido pago sem itens conta como um pedido com receita zero.

Retorne uma linha por mês e por cliente que tem pelo menos um pedido pago no mês. As colunas, nesta ordem, devem se chamar `mes` (texto `AAAA-MM`), `cliente_id`, `nome`, `pedidos_pagos`, `total_centavos` e `posicao`. A posição é a classificação densa dentro de cada mês, por receita decrescente, começando em 1. Receitas empatadas compartilham posição e a próxima posição não tem salto. Ordene a saída por mês, posição e id do cliente, todos crescentes.
