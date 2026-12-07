# Tarefa: migração da bilhetagem de ônibus + views + relatório (SQLite, 3 etapas)

O banco da bilhetagem guarda cada viagem numa tabela desnormalizada (veja `esquema_antigo.sql`
no diretório de trabalho): a linha vem como texto `'<codigo> - <nome>'`, a tarifa como texto em
reais e a data no formato brasileiro (dia e mês podem vir sem zero à esquerda). Queremos chegar ao esquema de `esquema_novo.sql`.

Escreva **`migracao.sql`**: um script SQL que, executado (com `executescript` do módulo
`sqlite3` do Python) num banco com o esquema antigo e dados, deixa o banco **exatamente** com o
esquema novo e todos os dados convertidos. Use uma transação (`BEGIN; ... COMMIT;`).

## Regras de conversão

- Tabelas finais: `cartoes` (mesmo esquema; dados antigos preservados), `linhas` e `viagens` com
  **exatamente** as colunas, tipos e restrições de `esquema_novo.sql`, mais o índice
  `idx_viagens_cartao_momento`. Nenhuma outra tabela pode sobrar (nada de tabelas temporárias
  ou de backup).
- `linhas`: uma linha por código distinto. O texto antigo sempre contém `' - '`; o código é o
  que vem **antes do primeiro** `' - '` e o nome é o que vem depois (nome pode conter `' - '`),
  ambos sem espaços nas pontas. O código **não diferencia maiúsculas**: é guardado em
  maiúsculas (`'b7'` e `'B7'` são a linha `'B7'`; códigos são ASCII). Se o mesmo código aparecer
  com nomes diferentes, vale o nome da viagem de **menor id**. Os `id` de `linhas` são 1, 2,
  3... na ordem crescente de `codigo` já em maiúsculas (comparação de texto padrão).
- `viagens`: mesmo `id` de antes.
  - `cartao` sem espaços nas pontas; agora é chave estrangeira para `cartoes(numero)`: todo
    cartão que aparece nas viagens e não existe em `cartoes` deve ser inserido lá com
    `tipo = 'desconhecido'`;
  - `linha_id` aponta para a linha do código correspondente;
  - `tarifa_centavos`: `'R$ 4,50'` → `450`, `'R$10,00'` → `1000`, `'R$ 0,00'` → `0`,
    `'R$ 1.234,50'` → `123450` (ponto = separador de milhar); a parte decimal pode ter 1 casa
    ou faltar: `'R$ 4,5'` → `450`, `'R$ 4'` → `400`, `'R$ 1.234'` → `123400`;
  - `momento`: `'05/03/2026 07:40'`, `'5/3/2026 07:40'` e `'5/3/2026 7:40'` → `'2026-03-05 07:40'`
    (dia, mês e hora com 1 ou 2 dígitos; minuto sempre com 2);
  - **duplicatas**: viagens com o mesmo cartão, a mesma linha e o mesmo momento (depois das
    normalizações acima) são registros repetidos da catraca — fica só a de **menor id**.

## Data inexistente = migração inteira falha

Se **alguma** viagem tiver uma data que não existe no calendário (`'31/2/2026'`, `'29/2/2025'`,
`'31/4/2026'`; `'29/2/2024'` é válida — ano bissexto), o script deve **falhar** (o
`executescript` lança uma exceção `sqlite3.Error`) e, depois de `con.rollback()`, o banco deve
estar **exatamente** como antes (esquema antigo, mesmos dados, nenhum cartão inserido, nenhuma
tabela nova, temporária ou não). Atenção: `date()` do SQLite não rejeita `'2026-02-31'`.

Exemplo: a viagem antiga `(7, ' 0042 ', '101 - Centro - Via Norte', 'R$4,50', '05/03/2026 07:40')`
vira a linha `('101', 'Centro - Via Norte')` e a viagem `(7, '0042', <id da linha 101>, 450,
'2026-03-05 07:40')`.

## Etapa 2 — `views.sql` (roda depois da migração, sobre o esquema novo)
Crie **exatamente** duas views (nenhuma tabela):
- `v_viagens`: uma linha por viagem com as colunas `id, cartao, tipo, codigo, linha, tarifa_centavos,
  momento, dia, hora` — `tipo` do cartão, `codigo` e `linha` (= nome) da linha, `dia` = `'AAAA-MM-DD'`
  do momento e `hora` = hora do momento como inteiro (0–23).
- `v_receita_diaria` (sobre `v_viagens`): uma linha por (`dia`, `codigo`) com movimento, colunas
  `dia, codigo, linha, viagens, cartoes, receita_centavos, gratuidades` — `cartoes` = cartões
  distintos, `gratuidades` = viagens com tarifa 0.

## Etapa 3 — `relatorio.sql` (um único `SELECT` sobre `v_receita_diaria`)
Parâmetros `:inicio` e `:fim` (`'AAAA-MM-DD'`, os dois dias inclusive; se `:fim < :inicio`, nenhuma
linha). Uma linha por linha de ônibus com movimento no período, colunas
`codigo, linha, viagens, receita, dias, media_diaria_centavos, dia_pico`: `receita` como texto
`'R$ 1.234,50'` (ponto no milhar, sempre 2 casas: `'R$ 0,00'`); `dias` = dias com movimento;
`media_diaria_centavos` = receita / dias em centavos inteiros, arredondada **meio para cima**;
`dia_pico` = dia com mais viagens (empate → o mais antigo). Ordem: receita decrescente, depois `codigo`.

Os testes checam cada etapa isoladamente (a migração em bancos antigos; as views e o relatório em
bancos já no esquema novo montados pelo próprio teste — o relatório roda sobre views de referência)
e o fluxo inteiro (banco antigo → `migracao.sql` → `views.sql` → `relatorio.sql`), em bancos pequenos
com casos de borda e em bancos gerados maiores.
