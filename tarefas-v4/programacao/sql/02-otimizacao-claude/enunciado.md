# Tarefa: otimizar consultas da rede de bibliotecas (SQLite)

O diretório de trabalho tem o esquema `esquema.sql` (não altere) e duas consultas usadas pelo
painel da rede de bibliotecas, que ficaram lentas com milhões de empréstimos:

- `relatorio_mensal.sql` — parâmetros `:unidade` (id) e `:mes` (texto `'AAAA-MM'`);
- `ultimos_do_leitor.sql` — parâmetro `:leitor` (id).

Também há `indices.sql`, hoje sem nenhum índice.

**Otimize**: escreva em `indices.sql` os `CREATE INDEX` necessários (só comandos
`CREATE INDEX`; não altere tabelas nem dados) e, se preciso, reescreva as duas consultas —
cada arquivo continua com um único `SELECT`, os mesmos parâmetros nomeados, as mesmas colunas e
**exatamente o mesmo resultado** (mesmas linhas, na mesma ordem) que a versão atual, para
quaisquer dados válidos do esquema (datas sempre `'AAAA-MM-DD'`; `:mes` sempre um mês válido,
inclusive dezembro).

Os testes criam um banco em memória (`esquema.sql` + `indices.sql` + dados) e verificam, com
`EXPLAIN QUERY PLAN`:

1. `relatorio_mensal.sql`: a tabela `emprestimos` é acessada **só** com `SEARCH` usando um índice
   que restringe ao mesmo tempo a unidade e o intervalo de datas — no plano, o detalhe do acesso
   a `emprestimos` contém `unidade_id=?` e também `data_emprestimo>?` ou `data_emprestimo<?`.
   Nenhum `SCAN` (de nenhuma tabela) no plano; `USE TEMP B-TREE` é permitido aqui.
2. `ultimos_do_leitor.sql`: `emprestimos` acessada com `SEARCH` por `leitor_id=?`, sem
   `SCAN` de nenhuma tabela e **sem** `USE TEMP B-TREE` (a ordenação deve vir do índice).

Além do plano, os testes comparam os resultados com os das consultas originais em vários
parâmetros e conferem que o relatório otimizado (com os seus índices) executa bem menos instruções da VM
do SQLite que o original no banco sem índices.
