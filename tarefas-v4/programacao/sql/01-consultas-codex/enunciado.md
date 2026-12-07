# Classifique clientes por receita mensal

Implemente quatro arquivos para SQLite. O runner aplica receitas.sql e mensal.sql nessa ordem na mesma conexão, então executa relatorio.sql ou auditoria.sql como consulta única. Use as tabelas abaixo.

```sql
CREATE TABLE clientes (id INTEGER PRIMARY KEY, nome TEXT NOT NULL);
CREATE TABLE pedidos (id INTEGER PRIMARY KEY, cliente_id INTEGER NOT NULL REFERENCES clientes(id),
                      criado_em TEXT NOT NULL, status TEXT NOT NULL);
CREATE TABLE itens_pedido (pedido_id INTEGER NOT NULL REFERENCES pedidos(id),
                           quantidade INTEGER NOT NULL, preco_centavos INTEGER NOT NULL);
CREATE TABLE ajustes_pedido (pedido_id INTEGER NOT NULL REFERENCES pedidos(id),
                             tipo TEXT NOT NULL, centavos INTEGER NOT NULL);
```

`criado_em` é uma data válida no formato `AAAA-MM-DD`. Apenas pedidos de status `pago` entram no relatório. A receita líquida é calculada **por pedido**, antes de somar por cliente. Quantidades, preços e ajustes são não negativos e toda soma intermediária cabe em um inteiro de SQLite.

1. Some `quantidade * preco_centavos` de todos os itens, usando zero quando não houver itens.
2. Some todos os ajustes de cada tipo `desconto`, `frete` e `estorno` separadamente e com distinção de caixa. Ignore tipos desconhecidos. Linhas repetidas são ocorrências independentes, tanto para itens quanto para ajustes.
3. Abata o desconto do valor dos itens e aplique piso zero antes de qualquer outro cálculo.
4. Só acrescente o frete se o valor após desconto for estritamente positivo.
5. Abata o estorno do valor acima e aplique novamente piso zero. Estornos nunca reduzem a receita de outros pedidos.
6. Todo pedido pago conta uma vez, inclusive sem itens ou com receita líquida zero. Use apenas a receita líquida na classificação.

Retorne uma linha por mês e por cliente que tem pelo menos um pedido pago no mês. As colunas, nesta ordem, devem se chamar `mes` (texto `AAAA-MM`), `cliente_id`, `nome`, `pedidos_pagos`, `total_centavos` e `posicao`. A posição é a classificação densa dentro de cada mês, por receita decrescente, começando em 1. Receitas empatadas compartilham posição e a próxima posição não tem salto. Ordene a saída por mês, posição e id do cliente, todos crescentes.

## Arquivos e views

7. `receitas.sql` cria a view `receitas_pedido(pedido_id, cliente_id, mes, bruto, desconto, frete, estorno, liquido)`, com uma linha por pedido de status exatamente `pago` (`mes` no formato `AAAA-MM`). Os valores monetários são inteiros. Registre desconto e estorno efetivamente abatidos, limitados aos saldos das etapas 3 e 5, e somente o frete de fato acrescido. Por exemplo, pedido sem itens tem todos os valores efetivos iguais a zero.
8. `mensal.sql` cria a view `classificacao_mensal(mes, cliente_id, pedidos_pagos, total_centavos, pedidos_zerados, posicao, total_anterior, posicao_anterior)` a partir de `receitas_pedido`. Conte pedidos com liquido zero em pedidos_zerados. Os últimos dois campos usam o mesmo cliente no mês calendário imediatamente anterior, inclusive na virada do ano. Sem esse mês para o cliente, ambos ficam NULL. `relatorio.sql` produz o relatório acima a partir dessa view e de `clientes`.
9. `auditoria.sql` usa as duas views e devolve as seguintes colunas, em ordem.

    mes, nivel, cliente_id, clientes, pedidos_pagos, pedidos_zerados,
    bruto, desconto, frete, estorno, liquido,
    posicao, total_anterior, posicao_anterior, variacao, ganho_posicoes, tendencia,
    altas, quedas, estaveis, sem_historico

   Por cliente e mês, use nivel "cliente", clientes = 1 e some seus pedidos. Variacao é liquido menos total_anterior. Ganho_posicoes é posicao_anterior menos posicao. A tendência é "alta", "queda" ou "estavel" conforme a variação, ou "sem_historico" quando não há mês anterior (variação e ganho NULL). As últimas quatro colunas são 0 ou 1, conforme a tendência. Antes dos clientes de cada mês, emita linha de nivel "mes" somando clientes, pedidos e valores monetários, bem como as quatro contagens de tendências. Deixe cliente_id e os campos de posicao até tendencia em NULL nessa linha mensal. Ordene por mês crescente, total mensal primeiro, depois posição e cliente_id crescentes.
