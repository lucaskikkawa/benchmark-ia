# Tarefa: consultas SQL do campeonato (SQLite)

O arquivo `esquema.sql` (no diretório de trabalho) define as tabelas de um campeonato de futebol:
`times`, `jogadores`, `partidas` e `gols`. Leia os comentários do esquema (partida com gols
`NULL` ainda não foi realizada; `gols.contra = 1` é gol contra).

Escreva **4 consultas**, uma por arquivo, em `consultas/` (cada arquivo contém um único
`SELECT`, podendo usar `WITH`; SQLite 3.46, window functions disponíveis). Os testes criam um
banco em memória com o esquema, inserem dados, executam o seu arquivo e comparam as linhas
retornadas **na ordem** pedida e com os **nomes de coluna** pedidos.

Vitória = 3 pontos, empate = 1, derrota = 0. Só partidas realizadas contam.

1. **`consultas/artilheiros.sql`** — colunas `jogador, time, gols`: jogadores com pelo menos um
   gol, sem contar gols contra; `time` é o nome do time do jogador. Ordem: `gols` decrescente,
   depois `jogador` e depois `time` crescentes.

2. **`consultas/classificacao.sql`** — colunas `time, pontos, jogos, vitorias, saldo`: uma linha
   para **cada** time cadastrado (time sem partidas realizadas aparece com tudo zero).
   `saldo` = gols marcados − gols sofridos. Ordem: `pontos` desc, `vitorias` desc, `saldo` desc,
   `time` asc.

3. **`consultas/artilheiro_por_time.sql`** — colunas `time, jogador, gols`: para cada time, o
   jogador do time com mais gols (sem contar gols contra); empate → menor `jogador` (ordem
   alfabética). Times sem nenhum gol válido de jogador seu não aparecem. Ordem: `time` asc.

4. **`consultas/pontos_acumulados.sql`** — colunas `time, rodada, pontos, acumulado`: uma linha
   por time e partida realizada, com os pontos que o time ganhou nessa partida e o total
   acumulado do time até essa rodada (inclusive). Ordem: `time` asc, `rodada` asc.

Comparação de texto: a padrão do SQLite (`BINARY`). Não altere `esquema.sql`.
