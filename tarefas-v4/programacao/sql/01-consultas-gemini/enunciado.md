# 01 - Pipeline Analítico de Desempenho Acadêmico (SQLite)

Implemente 01_views_base.sql, 02_metricas_academicas.sql, 03_evolucao_e_coortes.sql e 04_relatorio_executivo.sql para SQLite 3.46. Use esquema.sql e dados_exemplo.sql fornecidos. Código de disciplina ASCII alfanumérico e créditos positivos. Semestre no formato YYYY.S (S em {1,2}), com espaços externos permitidos.

Recrie somente as próprias views (DROP VIEW IF EXISTS seguido de CREATE VIEW). Use apenas as fontes indicadas. Percentuais e médias usam divisão real, proteção contra zero e ROUND(...,2) nativo. Evite subconsultas correlacionadas quadráticas.

Finalizada tem nota não nula e status aprovado/reprovado. Aprovação efetiva é finalizada com status aprovado e frequência >=75. Reprovação por falta é finalizada com frequência <75. Trancada tem status trancado, inclusive se houver nota.

## Etapa 1: `01_views_base.sql`
Consome as tabelas base (`matriculas`, `alunos`, `cursos`, `disciplinas`) e define:

### `vw_matriculas_enriquecidas`
Normaliza `TRIM(a.nome)`, `TRIM(c.nome)`, `TRIM(c.area)`, `UPPER(TRIM(d.codigo))` e `TRIM(m.semestre)` (antes de extrair ano/período). Calcula `ano_semestre = CAST(SUBSTR(semestre, 1, 4) AS INTEGER)` e `sem_idx = ano_semestre * 2 + (CAST(SUBSTR(semestre, 6, 1) AS INTEGER) - 1)`.
- **Colunas (nesta ordem)**: `matricula_id`, `aluno_id`, `aluno_nome`, `aluno_status`, `ano_ingresso`, `curso_id`, `curso_nome`, `curso_area`, `disciplina_id`, `disciplina_codigo`, `creditos`, `semestre`, `ano_semestre`, `sem_idx`, `nota`, `frequencia`, `matricula_status`, `eh_finalizada`, `eh_aprovacao_efetiva`, `eh_reprovacao_falta`, `eh_trancada` (flags inteiras `0` ou `1`).

### `vw_ultimas_tentativas`
Consome `vw_matriculas_enriquecidas` filtrando `eh_finalizada = 1` e mantém, para cada `(aluno_id, disciplina_id)`, apenas a tentativa mais recente por `sem_idx DESC, matricula_id DESC` (um `'trancado'` posterior não substitui uma finalizada anterior).
- **Colunas (nesta ordem)**: `matricula_id`, `aluno_id`, `aluno_nome`, `aluno_status`, `ano_ingresso`, `curso_id`, `curso_nome`, `disciplina_id`, `disciplina_codigo`, `creditos`, `semestre`, `sem_idx`, `nota`, `frequencia`, `eh_aprovacao_efetiva`, `eh_reprovacao_falta`.

## Etapa 2: `02_metricas_academicas.sql`

- vw_desempenho_cursos usa cursos, alunos e vw_matriculas_enriquecidas sem multiplicar linhas. Inclua cursos vazios e apare nome e área. Colunas em ordem: curso_id, curso_nome, curso_area, total_alunos_ativos (distintos), total_matriculas (todas), media_notas (ponderada por créditos das finalizadas, NULL se nenhuma), taxa_aprovacao_pct (efetivas/finalizadas), taxa_aprovacao_ponderada_pct (créditos efetivos/finalizados), taxa_reprovacao_falta_pct (faltas/finalizadas), taxa_trancamento_pct (trancadas/todas). Contagens sem dados são zero, taxas sem denominador 0.0.
- vw_alunos_destaque usa só vw_ultimas_tentativas. Exija aluno ativo/concluído, ao menos duas disciplinas finalizadas e seis créditos, frequência ponderada >=75 antes de arredondar. cr e media_frequencia são ponderados por créditos; creditos_aprovados soma créditos efetivos, taxa_aprovacao_aluno_pct é créditos efetivos/total em percentual. Calcule DENSE_RANK por curso_id sobre (cr DESC, creditos_aprovados DESC, media_frequencia DESC), com métricas arredondadas. Retenha posições 1–3. Colunas: curso_id, curso_nome, aluno_id, aluno_nome, ano_ingresso, cr, creditos_aprovados, taxa_aprovacao_aluno_pct, media_frequencia, posicao.
- `vw_disciplinas_gargalo` consome **exclusivamente** `vw_matriculas_enriquecidas` e `vw_ultimas_tentativas` (pré-agregando cada fonte para evitar produto cartesiano). Inclua apenas pares `(curso_id, disciplina_id)` com `>= 2` matrículas finalizadas (`eh_finalizada = 1`):
  - `tentativas_finalizadas`: total de linhas com `eh_finalizada = 1` na disciplina/curso;
  - `alunos_distintos`: total de linhas (alunos distintos) em `vw_ultimas_tentativas` para `(curso_id, disciplina_id)`;
  - `alunos_reincidentes`: contagem de `aluno_id` distintos com `>= 2` linhas com `eh_finalizada = 1` nessa `(curso_id, disciplina_id)`;
  - `taxa_reprovacao_tentativas_pct`: `ROUND(100.0 * SUM(1 - eh_aprovacao_efetiva) / COUNT(*), 2)` sobre finalizadas em `vw_matriculas_enriquecidas`;
  - `taxa_reprovacao_final_pct`: `ROUND(100.0 * SUM(1 - eh_aprovacao_efetiva) / COUNT(*), 2)` sobre `vw_ultimas_tentativas`;
  - `taxa_reincidencia_pct`: `ROUND(100.0 * alunos_reincidentes / alunos_distintos, 2)`;
  - `indice_gargalo`: `ROUND(0.50 * taxa_reprovacao_final_pct + 0.30 * taxa_reprovacao_tentativas_pct + 0.20 * taxa_reincidencia_pct, 2)`;
  - `pos_gargalo`: `DENSE_RANK() OVER (PARTITION BY curso_id ORDER BY indice_gargalo DESC, taxa_reprovacao_final_pct DESC, alunos_reincidentes DESC, disciplina_codigo ASC)`.
  - **Colunas (nesta ordem)**: `curso_id`, `disciplina_id`, `disciplina_codigo`, `creditos`, `tentativas_finalizadas`, `alunos_distintos`, `alunos_reincidentes`, `taxa_reprovacao_tentativas_pct`, `taxa_reprovacao_final_pct`, `taxa_reincidencia_pct`, `indice_gargalo`, `pos_gargalo`.

## Etapa 3: `03_evolucao_e_coortes.sql`

### `vw_evolucao_semestral`
Consome **exclusivamente** `vw_matriculas_enriquecidas` filtrando `eh_finalizada = 1`. Agrupa por `(aluno_id, aluno_nome, curso_id, semestre, sem_idx)`:
- `creditos_semestre = SUM(creditos)`; `media_semestre = ROUND(SUM(nota * creditos) * 1.0 / SUM(creditos), 2)`.
- Janelas por `aluno_id` ordenadas por `sem_idx ASC`:
  - `semestres_desde_anterior = sem_idx - LAG(sem_idx)` (`NULL` no 1º);
  - `media_anterior = LAG(media_semestre)` (`NULL` no 1º);
  - `variacao = ROUND(media_semestre - media_anterior, 2)` (`NULL` no 1º);
  - `media_acumulada`: média aritmética simples acumulada dos `media_semestre` já arredondados (`ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`), `ROUND(..., 2)`;
  - `media_movel_3`: média aritmética simples de `media_semestre` nos últimos 3 registros (`ROWS BETWEEN 2 PRECEDING AND CURRENT ROW`), `ROUND(..., 2)`, **somente se** os 3 semestres forem consecutivos sem lacuna (`LAG(sem_idx, 2) = sem_idx - 2`); senão `NULL`;
  - `tendencia`: `'inicial'` se `media_anterior IS NULL`; `'melhora'` se `variacao >= 0.5`; `'queda'` se `variacao <= -0.5`; `'estavel'` nos demais casos (mesmo com lacuna);
  - `sequencia_quedas`: comprimento (inteiro `>= 0`) da sequência consecutiva de semestres **sem lacuna** (`semestres_desde_anterior = 1` entre quedas adjacentes) com `tendencia = 'queda'` terminando na linha atual (`0` se `tendencia <> 'queda'`; uma `'queda'` após lacuna ou após outra tendência inicia nova sequência em `1`).
- **Colunas**: `aluno_id`, `aluno_nome`, `curso_id`, `semestre`, `sem_idx`, `creditos_semestre`, `media_semestre`, `semestres_desde_anterior`, `media_anterior`, `variacao`, `media_acumulada`, `media_movel_3`, `tendencia`, `sequencia_quedas`.

### `vw_evasao_coortes`
Consome `cursos`, `alunos` e `vw_matriculas_enriquecidas` (sem consultar `matriculas`/`disciplinas` diretamente). Exclui `alunos.status = 'transferido'` do numerador e denominador; inclui apenas coortes `(curso_id, ano_ingresso)` com `>= 1` aluno não transferido e normaliza `TRIM(c.nome)`.
- `total_coorte`: alunos não transferidos; `evadidos`: alunos com `status = 'evadido'`;
- `evadidos_sem_aprovacao`: evadidos sem nenhuma linha com `eh_aprovacao_efetiva = 1` em `vw_matriculas_enriquecidas` (inclui evadidos sem matrículas);
- `evadidos_precoce`: evadidos sem matrícula finalizada (`eh_finalizada = 1`) **ou** cujo maior `ano_semestre` entre finalizadas seja `<= alunos.ano_ingresso` (trancamentos posteriores não descaracterizam);
- `taxa_evasao_pct = ROUND(100.0 * evadidos / total_coorte, 2)`;
- `media_evasao_curso_pct`: média aritmética simples de `taxa_evasao_pct` (já arredondada) entre as coortes do mesmo `curso_id`, `ROUND(..., 2)`;
- `delta_curso_pp = ROUND(taxa_evasao_pct - media_evasao_curso_pct, 2)`; `acima_media_curso = 1` se `taxa_evasao_pct > media_evasao_curso_pct`, senão `0`.
- **Colunas**: `curso_id`, `curso_nome`, `ano_ingresso`, `total_coorte`, `evadidos`, `evadidos_sem_aprovacao`, `evadidos_precoce`, `taxa_evasao_pct`, `media_evasao_curso_pct`, `delta_curso_pp`, `acima_media_curso`.

## Etapa 4: `04_relatorio_executivo.sql`
Consulta `SELECT` única consumindo **exclusivamente** `vw_desempenho_cursos`, `vw_alunos_destaque`, `vw_disciplinas_gargalo`, `vw_evolucao_semestral` e `vw_evasao_coortes`, retornando **1 linha por curso** de `vw_desempenho_cursos`:
- De `vw_desempenho_cursos`: `curso_id`, `curso_nome`, `curso_area`, `total_alunos_ativos`, `media_notas`, `taxa_aprovacao_ponderada_pct`.
- De `vw_evasao_coortes`: `media_evasao_curso_pct` (`0.0` se sem coortes); `coortes_acima_media` (`SUM(acima_media_curso)`, `0` se sem coortes); `total_evadidos_precoce` (`SUM(evadidos_precoce)`, `0` se sem coortes); `pior_coorte_ano` (`ano_ingresso` da coorte do curso com `evadidos > 0` em 1º lugar por `taxa_evasao_pct DESC, evadidos DESC, evadidos_sem_aprovacao DESC, ano_ingresso ASC`, ou `NULL` se nenhuma tiver `evadidos > 0`).
- De `vw_alunos_destaque`: `qtd_destaques` (`0` se nenhum); `melhor_cr` (`MAX(cr)`, `NULL` se nenhum); `lider_nome` (`aluno_nome` do 1º colocado do curso por `posicao ASC, taxa_aprovacao_aluno_pct DESC, ano_ingresso ASC, aluno_id ASC`, ou `NULL` se nenhum).
- De `vw_disciplinas_gargalo`: `qtd_disciplinas_gargalo` (contagem de disciplinas do curso com `indice_gargalo >= 40.0`, `0` se nenhuma) e `pior_disciplina_codigo` (`disciplina_codigo` da 1ª disciplina do curso por `pos_gargalo ASC, disciplina_codigo ASC`, ou `NULL` se o curso não possuir linhas em `vw_disciplinas_gargalo`).
- De `vw_evolucao_semestral`: considerando **apenas o último semestre** (maior `sem_idx`) de cada aluno no curso, `alunos_em_queda` (`tendencia = 'queda'`, `0` se nenhum), `alunos_em_melhora` (`tendencia = 'melhora'`, `0` se nenhum) e `alunos_queda_recorrente` (`sequencia_quedas >= 2`, `0` se nenhum).
- **Indicadores executivos**:
  - `indice_saude`: `NULL` se `media_notas IS NULL`; senão `ROUND(0.40 * (media_notas * 10.0) + 0.35 * taxa_aprovacao_ponderada_pct + 0.25 * (100.0 - media_evasao_curso_pct), 2)` (usando `media_evasao_curso_pct` já preenchida com `0.0`).
  - `nivel_alerta` (ordem de prioridade, comparando o `indice_saude` já arredondado):
    1. `'sem_dados'` se `media_notas IS NULL`;
    2. `'critico'` se `indice_saude < 55.0` OU `media_evasao_curso_pct >= 40.0` OU `taxa_reprovacao_falta_pct >= 30.0` OU `alunos_queda_recorrente >= 2`;
    3. `'atencao'` se `indice_saude < 75.0` OU `taxa_trancamento_pct >= 20.0` OU `alunos_em_queda > alunos_em_melhora` OU `qtd_disciplinas_gargalo >= 1`;
    4. `'saudavel'` caso contrário.
  - `ranking_area`: `NULL` se `indice_saude IS NULL`; senão `DENSE_RANK() OVER (PARTITION BY curso_area ORDER BY indice_saude DESC, taxa_aprovacao_ponderada_pct DESC, media_evasao_curso_pct ASC)` calculado **apenas entre cursos com `indice_saude IS NOT NULL`**.
- **Colunas (nesta ordem exata)**: `curso_id`, `curso_nome`, `curso_area`, `total_alunos_ativos`, `media_notas`, `taxa_aprovacao_ponderada_pct`, `media_evasao_curso_pct`, `coortes_acima_media`, `total_evadidos_precoce`, `pior_coorte_ano`, `qtd_destaques`, `melhor_cr`, `lider_nome`, `qtd_disciplinas_gargalo`, `pior_disciplina_codigo`, `alunos_em_queda`, `alunos_em_melhora`, `alunos_queda_recorrente`, `indice_saude`, `nivel_alerta`, `ranking_area`.
- **Ordenação final**: prioridade de `nivel_alerta` (`'critico'`, `'atencao'`, `'saudavel'`, `'sem_dados'`), depois `indice_saude ASC`, depois `curso_id ASC`.
