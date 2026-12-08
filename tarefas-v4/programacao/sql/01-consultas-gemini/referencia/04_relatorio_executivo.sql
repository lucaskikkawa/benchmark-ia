WITH destaques_ranqueados AS (
    SELECT
        curso_id, aluno_nome, cr,
        ROW_NUMBER() OVER (
            PARTITION BY curso_id
            ORDER BY posicao ASC, taxa_aprovacao_aluno_pct DESC, ano_ingresso ASC, aluno_id ASC
        ) AS rn_lider
    FROM vw_alunos_destaque
),
destaques_curso AS (
    SELECT curso_id, COUNT(*) AS qtd_destaques, MAX(cr) AS melhor_cr,
           MAX(CASE WHEN rn_lider = 1 THEN aluno_nome END) AS lider_nome
    FROM destaques_ranqueados
    GROUP BY curso_id
),
ultimo_semestre_aluno AS (
    SELECT curso_id, aluno_id, tendencia, sequencia_quedas,
           ROW_NUMBER() OVER (PARTITION BY curso_id, aluno_id ORDER BY sem_idx DESC) AS rn_ult
    FROM vw_evolucao_semestral
),
evolucao_curso AS (
    SELECT curso_id,
           SUM(CASE WHEN tendencia = 'queda' THEN 1 ELSE 0 END) AS alunos_em_queda,
           SUM(CASE WHEN tendencia = 'melhora' THEN 1 ELSE 0 END) AS alunos_em_melhora,
           SUM(CASE WHEN sequencia_quedas >= 2 THEN 1 ELSE 0 END) AS alunos_queda_recorrente
    FROM ultimo_semestre_aluno
    WHERE rn_ult = 1
    GROUP BY curso_id
),
gargalo_ranqueado AS (
    SELECT curso_id, disciplina_codigo, indice_gargalo,
           ROW_NUMBER() OVER (PARTITION BY curso_id ORDER BY pos_gargalo ASC, disciplina_codigo ASC) AS rn_garg
    FROM vw_disciplinas_gargalo
),
gargalo_curso AS (
    SELECT curso_id,
           SUM(CASE WHEN indice_gargalo >= 40.0 THEN 1 ELSE 0 END) AS qtd_disciplinas_gargalo,
           MAX(CASE WHEN rn_garg = 1 THEN disciplina_codigo END) AS pior_disciplina_codigo
    FROM gargalo_ranqueado
    GROUP BY curso_id
),
coortes_ranqueadas AS (
    SELECT
        curso_id, ano_ingresso, evadidos, evadidos_precoce, media_evasao_curso_pct, acima_media_curso,
        CASE WHEN evadidos > 0 THEN ROW_NUMBER() OVER (
            PARTITION BY curso_id, CASE WHEN evadidos > 0 THEN 1 ELSE 0 END
            ORDER BY taxa_evasao_pct DESC, evadidos DESC, evadidos_sem_aprovacao DESC, ano_ingresso ASC
        ) END AS rn_pior
    FROM vw_evasao_coortes
),
coortes_curso AS (
    SELECT
        curso_id,
        MAX(media_evasao_curso_pct) AS media_evasao_curso_pct,
        SUM(acima_media_curso) AS coortes_acima_media,
        SUM(evadidos_precoce) AS total_evadidos_precoce,
        MAX(CASE WHEN rn_pior = 1 THEN ano_ingresso END) AS pior_coorte_ano
    FROM coortes_ranqueadas
    GROUP BY curso_id
),
consolidado AS (
    SELECT
        d.curso_id, d.curso_nome, d.curso_area, d.total_alunos_ativos, d.media_notas,
        d.taxa_aprovacao_ponderada_pct, d.taxa_reprovacao_falta_pct, d.taxa_trancamento_pct,
        COALESCE(co.media_evasao_curso_pct, 0.0) AS media_evasao_curso_pct,
        COALESCE(co.coortes_acima_media, 0) AS coortes_acima_media,
        COALESCE(co.total_evadidos_precoce, 0) AS total_evadidos_precoce,
        co.pior_coorte_ano,
        COALESCE(ds.qtd_destaques, 0) AS qtd_destaques,
        ds.melhor_cr, ds.lider_nome,
        COALESCE(ga.qtd_disciplinas_gargalo, 0) AS qtd_disciplinas_gargalo,
        ga.pior_disciplina_codigo,
        COALESCE(ev.alunos_em_queda, 0) AS alunos_em_queda,
        COALESCE(ev.alunos_em_melhora, 0) AS alunos_em_melhora,
        COALESCE(ev.alunos_queda_recorrente, 0) AS alunos_queda_recorrente,
        CASE WHEN d.media_notas IS NOT NULL THEN ROUND(
            0.40 * (d.media_notas * 10.0)
            + 0.35 * d.taxa_aprovacao_ponderada_pct
            + 0.25 * (100.0 - COALESCE(co.media_evasao_curso_pct, 0.0)), 2
        ) END AS indice_saude
    FROM vw_desempenho_cursos d
    LEFT JOIN coortes_curso co ON co.curso_id = d.curso_id
    LEFT JOIN destaques_curso ds ON ds.curso_id = d.curso_id
    LEFT JOIN gargalo_curso ga ON ga.curso_id = d.curso_id
    LEFT JOIN evolucao_curso ev ON ev.curso_id = d.curso_id
),
classificado AS (
    SELECT
        *,
        CASE
            WHEN media_notas IS NULL THEN 'sem_dados'
            WHEN indice_saude < 55.0 OR media_evasao_curso_pct >= 40.0 OR taxa_reprovacao_falta_pct >= 30.0 OR alunos_queda_recorrente >= 2 THEN 'critico'
            WHEN indice_saude < 75.0 OR taxa_trancamento_pct >= 20.0 OR alunos_em_queda > alunos_em_melhora OR qtd_disciplinas_gargalo >= 1 THEN 'atencao'
            ELSE 'saudavel'
        END AS nivel_alerta,
        CASE WHEN indice_saude IS NOT NULL THEN DENSE_RANK() OVER (
            PARTITION BY curso_area, CASE WHEN indice_saude IS NULL THEN 1 ELSE 0 END
            ORDER BY indice_saude DESC, taxa_aprovacao_ponderada_pct DESC, media_evasao_curso_pct ASC
        ) END AS ranking_area
    FROM consolidado
)
SELECT
    curso_id, curso_nome, curso_area, total_alunos_ativos, media_notas,
    taxa_aprovacao_ponderada_pct, media_evasao_curso_pct, coortes_acima_media,
    total_evadidos_precoce, pior_coorte_ano, qtd_destaques, melhor_cr, lider_nome,
    qtd_disciplinas_gargalo, pior_disciplina_codigo,
    alunos_em_queda, alunos_em_melhora, alunos_queda_recorrente,
    indice_saude, nivel_alerta, ranking_area
FROM classificado
ORDER BY
    CASE nivel_alerta WHEN 'critico' THEN 1 WHEN 'atencao' THEN 2 WHEN 'saudavel' THEN 3 ELSE 4 END ASC,
    indice_saude ASC,
    curso_id ASC;
