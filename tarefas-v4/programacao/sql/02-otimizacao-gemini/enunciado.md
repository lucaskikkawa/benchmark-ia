# 02 - Otimização de Pipeline Analítico Hospitalar (SQLite)

O diretório de trabalho contém `esquema.sql` (não modifique) e versões legadas lentas/incompletas dos 4 arquivos do pipeline (`01_indices.sql`, `02_views_preparacao.sql`, `03_consulta_relatorio.sql`, `04_ranking_alertas.sql`). Otimize e complete o **pipeline SQL em 4 arquivos**, compatível com **SQLite 3.46**:

1. `01_indices.sql` — DDL de índices compostos, parciais e de cobertura (`CREATE INDEX IF NOT EXISTS`).
2. `02_views_preparacao.sql` — DDL idempotente das views intermediárias (`vw_atendimentos_elegiveis`, `vw_metricas_atendimento`).
3. `03_consulta_relatorio.sql` — consulta `SELECT` única (CTEs permitidas) do relatório Top 50 consumindo **exclusivamente** `vw_metricas_atendimento`.
4. `04_ranking_alertas.sql` — consulta `SELECT` única (CTEs permitidas) do painel consolidado por unidade/mês consumindo **exclusivamente** `vw_metricas_atendimento`.

## Esquema (`esquema.sql`)
- `unidades(id, nome, cidade)`
- `medicos(id, nome, especialidade)`
- `atendimentos(id, unidade_id, medico_id, paciente_id, status, data_atendimento, duracao_min, custo_centavos)` — `status` ∈ `('concluido', 'cancelado', 'em_andamento')`, `data_atendimento` em `'YYYY-MM-DD HH:MM:SS'`, valores em centavos inteiros.
- `exames(id, atendimento_id, tipo, custo_centavos, urgente)` — `urgente` ∈ `{0, 1}`.

## Contratos por Etapa

### Etapa 1: `01_indices.sql`
- Deve conter **apenas** comandos `CREATE INDEX IF NOT EXISTS` (sem `DROP`, `CREATE TABLE/VIEW` ou DML), ser idempotente na reexecução, criar no máximo **6 índices** e sem índices redundantes (nenhum índice cujas colunas sejam prefixo exato de outro na mesma tabela com mesma cláusula `WHERE`).
- Os índices devem eliminar varreduras completas (`SCAN atendimentos` / `SCAN exames`) no `EXPLAIN QUERY PLAN` das etapas 2, 3 e 4 sobre bases volumosas (ex.: índice parcial `WHERE status = 'concluido'` em `atendimentos` e índice de cobertura em `exames`). O trabalho das consultas deve crescer abaixo de ordem quadrática quando aumenta o volume, com o mesmo perfil de dados.

### Etapa 2: `02_views_preparacao.sql`
- **Idempotência**: use `DROP VIEW IF EXISTS ...; CREATE VIEW ...` apenas para as duas views abaixo.
- **`vw_atendimentos_elegiveis`**:
  - Filtra `unidades.cidade = 'São Paulo'`, `medicos.especialidade = 'Cardiologia'`, `atendimentos.status = 'concluido'`, intervalo **sargable** cobrindo todo o 1º bimestre de 2024 (incluindo `2024-02-29`: `data_atendimento >= '2024-01-01 00:00:00' AND data_atendimento < '2024-03-01 00:00:00'`, sem envolver `data_atendimento` em `strftime` no `WHERE`) e `duracao_min` inclusivo em `20..180`.
  - Normaliza `TRIM(u.nome)` -> `unidade_nome`, `TRIM(m.nome)` -> `medico_nome` e `substr(a.data_atendimento, 1, 7)` -> `mes_ref`.
  - **Colunas (nesta ordem)**: `atendimento_id`, `unidade_id`, `unidade_nome`, `medico_id`, `medico_nome`, `paciente_id`, `data_atendimento`, `mes_ref`, `duracao_min`, `custo_atendimento`.
- **`vw_metricas_atendimento`**:
  - Consome `vw_atendimentos_elegiveis` com `LEFT JOIN exames` em **passagem única** (`GROUP BY`), sem subconsultas correlacionadas.
  - Filtro híbrido de relevância: mantém atendimentos com `custo_atendimento >= 20000 OR qtd_exames_urgentes >= 1`.
  - Cálculos em centavos inteiros:
    - `qtd_tipos_exames_distintos`: contagem de tipos distintos normalizados por `UPPER(TRIM(ex.tipo))` (`0` se sem exames).
    - `desconto_exames`: se `qtd_exames >= 3`, 10% de `custo_exames` arredondado meio-para-cima (`(custo_exames * 10 + 50) / 100`); senão `0`.
    - `taxa_urgencia`: `4000` se `qtd_exames_urgentes >= 3`; `2500` se `qtd_exames_urgentes >= 1`; `0` caso contrário.
    - `adicional_complexidade`: `1500` se `qtd_tipos_exames_distintos >= 3 AND duracao_min >= 90`; senão `0`.
    - `custo_total = custo_atendimento + custo_exames - desconto_exames + taxa_urgencia + adicional_complexidade`.
    - `pct_exames_custo`: `0.0` se `custo_total = 0`, senão `ROUND(100.0 * custo_exames / custo_total, 2)`.
    - `faixa_risco`: `'critico'` se `qtd_exames_urgentes >= 2 OR custo_total >= 50000`; `'alto'` se `qtd_exames_urgentes = 1 OR custo_total >= 30000`; `'moderado'` caso contrário.
  - **Colunas (nesta ordem)**: `atendimento_id`, `unidade_id`, `unidade_nome`, `medico_id`, `medico_nome`, `paciente_id`, `data_atendimento`, `mes_ref`, `custo_atendimento`, `qtd_exames`, `qtd_exames_urgentes`, `qtd_tipos_exames_distintos`, `custo_exames`, `custo_exames_urgentes`, `desconto_exames`, `taxa_urgencia`, `adicional_complexidade`, `custo_total`, `pct_exames_custo`, `faixa_risco`.

### Etapa 3: `03_consulta_relatorio.sql`
- Consome **exclusivamente** `vw_metricas_atendimento`.
- Define prioridade não alfabética de `faixa_risco`: `'critico' = 1`, `'alto' = 2`, `'moderado' = 3`.
- Calcula janelas sobre **todas as linhas** de `vw_metricas_atendimento` (antes do `LIMIT 50`):
  - Por `unidade_id`: `rank_unidade = ROW_NUMBER() OVER (PARTITION BY unidade_id ORDER BY prioridade_risco ASC, custo_total DESC, qtd_exames_urgentes DESC, data_atendimento DESC, atendimento_id DESC)` e `desvio_media_unidade = ROUND(custo_total - AVG(custo_total) OVER (PARTITION BY unidade_id), 2)`.
  - Por `paciente_id` (em todas as unidades e meses, ordenado por `data_atendimento ASC, atendimento_id ASC`): `dias_desde_anterior_paciente = CAST(julianday(substr(data_atendimento, 1, 10)) - julianday(substr(LAG(data_atendimento) OVER (...), 1, 10)) AS INTEGER)` (`NULL` no 1º atendimento do paciente) e `retorno_rapido = 1` se `dias_desde_anterior_paciente IS NOT NULL AND dias_desde_anterior_paciente <= 7`, senão `0`.
  - **Episódios de retorno contínuo por `paciente_id`** (gaps-and-islands global, cruzando unidades e meses): um novo episódio inicia sempre que `dias_desde_anterior_paciente IS NULL OR dias_desde_anterior_paciente > 7` (atendimentos consecutivos com `<= 7` dias pertencem ao mesmo episódio). Dentro de cada episódio do paciente (ordenado por `data_atendimento ASC, atendimento_id ASC`):
    - `ordem_no_episodio`: posição `1, 2, ...` do atendimento dentro do episódio (`ROW_NUMBER()`).
    - `custo_acumulado_episodio`: soma acumulada inteira de `custo_total` dentro do episódio até o atendimento atual (`ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`).
- **Colunas (nesta ordem)**: `atendimento_id`, `data_atendimento`, `mes_ref`, `medico_nome`, `unidade_nome`, `custo_atendimento`, `qtd_exames`, `qtd_exames_urgentes`, `custo_exames`, `custo_exames_urgentes`, `desconto_exames`, `custo_total`, `pct_exames_custo`, `faixa_risco`, `rank_unidade`, `desvio_media_unidade`, `dias_desde_anterior_paciente`, `retorno_rapido`, `ordem_no_episodio`, `custo_acumulado_episodio`.
- **Ordenação e corte**: `prioridade_risco ASC, custo_total DESC, qtd_exames_urgentes DESC, data_atendimento DESC, atendimento_id DESC`, `LIMIT 50`.

### Etapa 4: `04_ranking_alertas.sql`
- Consome **exclusivamente** `vw_metricas_atendimento` (recomenda-se `WITH ... AS MATERIALIZED` para evitar reavaliar a view).
- Antes de agrupar, identifica `retorno_rapido` e os **episódios globais do paciente** usando exatamente a mesma regra da Etapa 3 (`PARTITION BY paciente_id ORDER BY data_atendimento ASC, atendimento_id ASC`, sem restringir a unidade nem mês: um atendimento em `2024-02` até 7 dias após outro em `2024-01` ou em outra unidade continua o mesmo episódio). Um episódio `(paciente_id, num_episodio)` é considerado **episódio crítico de rede** se, somando todos os seus atendimentos em `vw_metricas_atendimento`, possuir `>= 2` atendimentos e `SUM(custo_total) >= 80000`.
- Agrupa por `(unidade_id, unidade_nome, mes_ref)` calculando:
  - `total_atendimentos`, `qtd_criticos`, `qtd_altos`, `qtd_moderados`, `pct_criticos = ROUND(100.0 * qtd_criticos / total_atendimentos, 2)`;
  - `custo_total_acumulado`, `desconto_total_acumulado`, `ticket_medio = ROUND(1.0 * SUM(custo_total) / COUNT(*), 2)`, `taxa_urgencia_media = ROUND(1.0 * SUM(taxa_urgencia) / COUNT(*), 2)`;
  - `qtd_pacientes_unicos = COUNT(DISTINCT paciente_id)`, `qtd_pacientes_recorrentes` (pacientes distintos com `>= 2` atendimentos naquela `(unidade_id, mes_ref)`), `qtd_retornos_rapidos = SUM(retorno_rapido)` e `qtd_episodios_criticos` (quantidade de episódios críticos de rede distintos com ao menos 1 atendimento naquela `(unidade_id, mes_ref)`).
  - `pct_concentracao_medico_lider`: participação percentual (`ROUND(100.0 * MAX(custo_medico) / custo_total_acumulado, 2)`, ou `0.0` se `custo_total_acumulado = 0`) do médico (agrupado por `medico_id`, não por `medico_nome`) com maior soma de `custo_total` naquela `(unidade_id, mes_ref)`.
- Por `unidade_id` ordenado por `mes_ref ASC`: `variacao_custo_mes_pct` = variação percentual de `custo_total_acumulado` frente ao registro anterior da mesma unidade (`NULL` se não houver mês anterior ou se o custo anterior for `0`; senão `ROUND(100.0 * (custo_total_acumulado - custo_anterior) / custo_anterior, 2)`).
- `nivel_alerta` (ordem de prioridade):
  1. `'vermelho'` se `pct_criticos >= 40.0` OU `qtd_criticos >= 5` OU `custo_total_acumulado >= 300000` OU `qtd_retornos_rapidos >= 3` OU `qtd_episodios_criticos >= 2`;
  2. `'amarelo'` se `pct_criticos >= 20.0` OU `qtd_pacientes_recorrentes >= 2` OU `ticket_medio >= 35000.0` OU `qtd_retornos_rapidos >= 1` OU `variacao_custo_mes_pct >= 50.0` OU `qtd_episodios_criticos >= 1` OU (`total_atendimentos >= 3` E `pct_concentracao_medico_lider >= 70.0`);
  3. `'verde'` caso contrário.
- `rank_mes`: `ROW_NUMBER() OVER (PARTITION BY mes_ref ORDER BY prioridade_alerta ASC, custo_total_acumulado DESC, qtd_criticos DESC, unidade_id ASC)` com `'vermelho' = 1`, `'amarelo' = 2`, `'verde' = 3`.
- **Colunas (nesta ordem)**: `unidade_id`, `unidade_nome`, `mes_ref`, `total_atendimentos`, `qtd_criticos`, `qtd_altos`, `qtd_moderados`, `pct_criticos`, `custo_total_acumulado`, `desconto_total_acumulado`, `ticket_medio`, `taxa_urgencia_media`, `qtd_pacientes_unicos`, `qtd_pacientes_recorrentes`, `qtd_retornos_rapidos`, `qtd_episodios_criticos`, `pct_concentracao_medico_lider`, `variacao_custo_mes_pct`, `nivel_alerta`, `rank_mes`.
- **Ordenação final**: `mes_ref ASC, rank_mes ASC`.

## Arquivos a entregar
- `01_indices.sql`, `02_views_preparacao.sql`, `03_consulta_relatorio.sql` e `04_ranking_alertas.sql`.
