# Tarefa: migração do esquema da bilhetagem de ônibus (SQLite)

O banco da bilhetagem guarda cada viagem numa tabela desnormalizada (veja `esquema_antigo.sql`
no diretório de trabalho): a linha vem como texto `'<codigo> - <nome>'`, a tarifa como texto em
reais e a data no formato brasileiro. Queremos chegar ao esquema de `esquema_novo.sql`.

Escreva **`migracao.sql`**: um script SQL que, executado (com `executescript` do módulo
`sqlite3` do Python) num banco com o esquema antigo e dados, deixa o banco **exatamente** com o
esquema novo e todos os dados convertidos. Use uma transação (`BEGIN; ... COMMIT;`).

## Regras de conversão

- Tabelas finais: `cartoes` (intocada: mesmo esquema e dados), `linhas` e `viagens` com
  **exatamente** as colunas, tipos e restrições de `esquema_novo.sql`, mais o índice
  `idx_viagens_cartao_momento`. Nenhuma outra tabela pode sobrar (nada de tabelas temporárias
  ou de backup).
- `linhas`: uma linha por código distinto. O texto antigo sempre contém `' - '`; o código é o
  que vem **antes do primeiro** `' - '` e o nome é o que vem depois (nome pode conter `' - '`),
  ambos sem espaços nas pontas. Se o mesmo código aparecer com nomes diferentes, vale o nome da
  viagem de **menor id**. Os `id` de `linhas` são 1, 2, 3... na ordem crescente de `codigo`
  (comparação de texto padrão).
- `viagens`: mesmo `id` de antes, todas as viagens preservadas.
  - `cartao` sem espaços nas pontas;
  - `linha_id` aponta para a linha do código correspondente;
  - `tarifa_centavos`: `'R$ 4,50'` → `450`, `'R$10,00'` → `1000`, `'R$ 0,00'` → `0`;
  - `momento`: `'05/03/2026 07:40'` → `'2026-03-05 07:40'`.

Exemplo: a viagem antiga `(7, ' 0042 ', '101 - Centro - Via Norte', 'R$4,50', '05/03/2026 07:40')`
vira a linha `('101', 'Centro - Via Norte')` e a viagem `(7, '0042', <id da linha 101>, 450,
'2026-03-05 07:40')`.

Os testes comparam o esquema resultante (`PRAGMA table_info`, chaves estrangeiras, índice) e os
dados com o esperado, em bancos pequenos com casos de borda e em um banco gerado maior.
