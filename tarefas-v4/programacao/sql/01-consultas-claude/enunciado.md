# Tarefa: migração, views e relatório do campeonato (mini-projeto SQLite)

`esquema.sql` (no diretório de trabalho; **não altere**) é a versão 1 do banco de um campeonato de
futebol: `times`, `jogadores`, `partidas` (com o placar num texto `placar`) e `gols`. Leia os
comentários dele. Escreva **4 arquivos SQL** (SQLite 3.46, window functions disponíveis; os esboços
já estão no diretório de trabalho). Os testes criam um banco em memória, rodam `esquema.sql`, inserem dados na
versão 1 e executam, nesta ordem, `migracao.sql` e `views.sql` (como scripts, com `executescript`) e
depois `relatorio.sql` e `artilharia.sql` (cada um um único `SELECT`, pode usar `WITH`). Dados podem
ser inseridos **depois** das views (elas são consultadas de novo). Cada etapa também é testada
isoladamente: as views sobre uma migração de referência, e as duas consultas finais sobre migração e
views de referência (com as colunas exatamente como descritas abaixo).

## 1. `migracao.sql`

- `partidas` passa a ter **exatamente** as colunas `id, rodada, mandante_id, visitante_id,
  gols_mandante, gols_visitante, wo`, nessa ordem, sendo as três novas `INTEGER` (a coluna `placar`
  deixa de existir; os ids e os demais dados são mantidos).
- `placar` `'AxB'` → `gols_mandante = A`, `gols_visitante = B` (podem ter mais de um dígito),
  `wo = NULL`. `'WO-M'` → placar oficial 0 x 3 e `wo` = id do mandante; `'WO-V'` → 3 x 0 e `wo` = id
  do visitante. `NULL` → as três colunas `NULL` (não realizada). Não há outros formatos.
- Cria `punicoes(id INTEGER PRIMARY KEY, time_id INTEGER NOT NULL REFERENCES times(id), pontos INTEGER
  NOT NULL, motivo TEXT NOT NULL)` com `CHECK` que exige `pontos > 0`.

## 2. `views.sql` — três `VIEW`s (não tabelas)

- **`v_jogos(time_id, partida_id, rodada, gols_pro, gols_contra, pontos)`**: uma linha por time e
  partida realizada (`gols_mandante` não nulo), do ponto de vista desse time. Vitória = 3 pontos,
  empate = 1, derrota = 0 (W.O. pelo placar oficial).
- **`v_artilharia(jogador_id, time_id, gols)`**: gols de cada jogador (`time_id` = time do jogador),
  **sem** gols contra e **sem** gols de partidas com W.O.; só jogadores com pelo menos 1 gol.
- **`v_classificacao(posicao, time_id, pontos, jogos, vitorias, saldo, gols_pro)`**: uma linha para
  **cada** time (sem jogos → zeros). `pontos` = pontos das partidas **menos** a soma das punições do
  time (pode ficar negativo); `saldo` = gols pró − gols contra. `posicao` no estilo competição pelos
  critérios `pontos`, `vitorias`, `saldo`, `gols_pro` (todos decrescentes): times iguais nos quatro
  dividem a posição e a seguinte é pulada (1, 2, 2, 4).

## 3. `relatorio.sql`

Colunas `posicao, time, pontos, jogos, aproveitamento, artilheiro, gols_artilheiro, forma`, uma
linha por time, ordenadas por `posicao` e depois `time` (nome, comparação padrão `BINARY`).

- `posicao`, `pontos`, `jogos`: de `v_classificacao`; `time` = nome do time.
- `aproveitamento`: pontos **conquistados em campo** (sem descontar punições) × 100 / (3 × jogos),
  inteiro arredondado meio-para-cima (3 pontos em 8 jogos → 13); `NULL` se não há jogos.
- `artilheiro`, `gols_artilheiro`: nome e gols do jogador do time com mais gols em `v_artilharia`;
  empate → menor nome; time sem gols válidos → ambos `NULL`.
- `forma`: resultados das **3 últimas** partidas realizadas do time (por `rodada`), da mais antiga
  para a mais recente, como letras `V`/`E`/`D` concatenadas (ex.: `'VED'`; com menos de 3 jogos, só
  as que houver, ex.: `'D'`); `NULL` se não há jogos.

## 4. `artilharia.sql`

Colunas `posicao, jogador, time, gols, participacao`, uma linha por linha de `v_artilharia`,
ordenadas por `posicao`, depois `jogador` e depois `time` (nomes, comparação `BINARY`).

- `posicao`: estilo competição por `gols` decrescente (empatados dividem a posição; a seguinte é pulada).
- `jogador`, `time`: nomes do jogador e do time dele; `gols`: de `v_artilharia`.
- `participacao`: `gols × 100 / (soma dos gols do time em v_artilharia)`, inteiro arredondado meio-para-cima (1 de 3 → 33; 2 de 3 → 67).
