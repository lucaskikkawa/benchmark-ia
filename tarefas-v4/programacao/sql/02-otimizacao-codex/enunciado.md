# Acelere a consulta de entregas por centro

O arquivo `buscar.sql` lista entregas em SQLite. Preserve sua saída e acelere a consulta para tabelas com muitos envios. Entregue a consulta em `buscar.sql` e as instruções de criação de índices em `indices.sql`. O runner aplica `indices.sql` antes de consultar. A tabela abaixo é a única existente.

```sql
CREATE TABLE envios (
    id INTEGER PRIMARY KEY,
    centro TEXT NOT NULL,
    situacao TEXT NOT NULL,
    ocorrido_em TEXT NOT NULL,
    peso_g INTEGER NOT NULL
);
```

`ocorrido_em` é um horário válido no formato fixo `AAAA-MM-DDTHH:MM:SS`, sem fuso, e centros armazenados e consultados usam ASCII. Use os parâmetros nomeados `:centro`, `:inicio`, `:fim` e `:limite`. As datas são `AAAA-MM-DD` válidas, os limites do intervalo são inclusivos por dia e um intervalo invertido retorna vazio. Compare o centro sem distinção de caixa e selecione apenas `situacao = 'entregue'`. Retorne `id, ocorrido_em, peso_g` em ordem decrescente de horário e depois de id. `:limite` é inteiro não negativo.

Em `EXPLAIN QUERY PLAN` no esquema dado, a busca deve usar índice com igualdade para o centro e com limite inferior e superior de `ocorrido_em`, sem tabela temporária para ordenar. Não altere as linhas ou colunas de `envios`.
