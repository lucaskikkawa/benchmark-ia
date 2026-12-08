# Tarefa: otimizar consultas da rede de bibliotecas (SQLite)

O diretório de trabalho tem o esquema `esquema.sql` (não altere), `indices.sql`, as views de
`views.sql` e cinco consultas do painel da rede de bibliotecas, que ficaram lentas com milhões de
empréstimos. A ordem de carga é `esquema.sql` → `indices.sql` → `views.sql`; as quatro primeiras
consultas leem as tabelas e a quinta (`painel.sql`) encadeia as views:

- `relatorio_mensal.sql` — parâmetros `:unidade` (id) e `:mes` (texto `'AAAA-MM'`);
- `ultimos_do_leitor.sql` — parâmetro `:leitor` (id);
- `atrasados_abertos.sql` — parâmetros `:unidade` (id), `:hoje` (texto `'AAAA-MM-DD'`) e
  `:min_dias` (inteiro >= 0: só atrasos de **mais** de `:min_dias` dias);
- `livros_populares.sql` — parâmetros `:unidade` (id), `:inicio` e `:fim` (textos
  `'AAAA-MM-DD'`, os dois dias inclusive; `:fim` pode ser anterior a `:inicio`).

- `painel.sql` — parâmetros `:unidade`, `:mes` (`'AAAA-MM'`) e `:hoje` (`'AAAA-MM-DD'`): uma linha
  com `emprestimos_mes`, `leitores_mes`, `devolvidos_com_atraso`, `atrasados_abertos` e
  `livro_do_mes`, lendo `emprestimos` **só pelas views** `v_emprestimos` e `v_abertos`.

`views.sql` cria exatamente as views `v_emprestimos` e `v_abertos` (contrato: mesmos nomes,
colunas, na mesma ordem, e mesmas linhas para dados válidos — você pode reescrever a definição).
`indices.sql` hoje não tem nenhum índice.

**Otimize**: escreva em `indices.sql` os `CREATE INDEX` necessários (só comandos
`CREATE INDEX`, **no máximo 3 índices** para tudo; índices parciais são permitidos; não altere
tabelas nem dados), reescreva as views se preciso e reescreva as cinco consultas —
cada arquivo continua com um único `SELECT`, os mesmos parâmetros nomeados, as mesmas colunas e
**exatamente o mesmo resultado** (mesmas linhas, na mesma ordem) que a versão atual, para
quaisquer dados válidos do esquema (datas sempre `'AAAA-MM-DD'`; `:mes` sempre um mês válido,
inclusive dezembro; `:hoje` sempre uma data válida; chaves estrangeiras sempre válidas).

Os testes criam um banco em memória (`esquema.sql` + `indices.sql` + dados) e verificam, com
`EXPLAIN QUERY PLAN`:

1. `relatorio_mensal.sql`: a tabela `emprestimos` é acessada **só** com `SEARCH` usando um índice
   que restringe ao mesmo tempo a unidade e o intervalo de datas — no plano, o detalhe do acesso
   a `emprestimos` contém `unidade_id=?` e também `data_emprestimo>?` ou `data_emprestimo<?`.
   Esse acesso deve ser por **`COVERING INDEX`** (o índice tem todas as colunas de
   `emprestimos` que a consulta usa). Nenhum `SCAN` (de nenhuma tabela) no plano;
   `USE TEMP B-TREE` é permitido aqui.
2. `ultimos_do_leitor.sql`: `emprestimos` acessada com `SEARCH` por `leitor_id=?`, sem
   `SCAN` de nenhuma tabela e **sem** `USE TEMP B-TREE` (a ordenação deve vir do índice).
3. `atrasados_abertos.sql`: `emprestimos` acessada com `SEARCH` cujo detalhe contém
   `unidade_id=?` e `data_prevista<?`, sem `SCAN` de nenhuma tabela e **sem** `USE TEMP B-TREE`.
4. `livros_populares.sql`: como o relatório — `SEARCH` em `emprestimos` por `COVERING INDEX`
   com `unidade_id=?` e `data_emprestimo>?` ou `data_emprestimo<?`, nenhum `SCAN`
   (`USE TEMP B-TREE` permitido). O limite de 3 índices vale para as quatro consultas juntas.
5. `painel.sql`: nenhum `SCAN` de tabela (só `SCAN CONSTANT ROW` ou de CTEs materializadas); algum
   `SEARCH` por `COVERING INDEX` com `unidade_id=?` e `data_emprestimo>?`/`<?`, e algum `SEARCH`
   com `unidade_id=?` e `data_prevista<?` (os atrasados abertos via `v_abertos`). Uma consulta
   `SELECT COUNT(*) FROM v_abertos WHERE unidade_id = ? AND data_prevista < ?` também precisa
   usar `SEARCH` com `data_prevista<?`.

Além do plano, os testes comparam as views e os resultados com os originais em vários parâmetros
e conferem que o relatório, os atrasados, os livros populares e o painel otimizados (com os seus
índices e views) executam bem menos instruções da VM do SQLite que os originais no banco sem índices.
