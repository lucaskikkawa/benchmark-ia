DROP VIEW IF EXISTS vw_disciplinas_gargalo;
DROP VIEW IF EXISTS vw_desempenho_cursos;
DROP VIEW IF EXISTS vw_alunos_destaque;

CREATE VIEW vw_desempenho_cursos AS
WITH alunos_por_curso AS (
    SELECT curso_id, COUNT(*) FILTER (WHERE status = 'ativo') AS total_alunos_ativos
    FROM alunos
    GROUP BY curso_id
),
matriculas_por_curso AS (
    SELECT
        curso_id,
        COUNT(*) AS total_matriculas,
        ROUND(
            SUM(CASE WHEN eh_finalizada = 1 THEN nota * creditos END) * 1.0
            / NULLIF(SUM(CASE WHEN eh_finalizada = 1 THEN creditos END), 0),
            2
        ) AS media_notas,
        COALESCE(ROUND(100.0 * SUM(eh_aprovacao_efetiva) / NULLIF(SUM(eh_finalizada), 0), 2), 0.0) AS taxa_aprovacao_pct,
        COALESCE(
            ROUND(
                100.0 * SUM(CASE WHEN eh_aprovacao_efetiva = 1 THEN creditos ELSE 0 END)
                / NULLIF(SUM(CASE WHEN eh_finalizada = 1 THEN creditos ELSE 0 END), 0),
                2
            ),
            0.0
        ) AS taxa_aprovacao_ponderada_pct,
        COALESCE(ROUND(100.0 * SUM(eh_reprovacao_falta) / NULLIF(SUM(eh_finalizada), 0), 2), 0.0) AS taxa_reprovacao_falta_pct,
        COALESCE(ROUND(100.0 * SUM(eh_trancada) / NULLIF(COUNT(*), 0), 2), 0.0) AS taxa_trancamento_pct
    FROM vw_matriculas_enriquecidas
    GROUP BY curso_id
)
SELECT
    c.id AS curso_id,
    TRIM(c.nome) AS curso_nome,
    TRIM(c.area) AS curso_area,
    COALESCE(ac.total_alunos_ativos, 0) AS total_alunos_ativos,
    COALESCE(mc.total_matriculas, 0) AS total_matriculas,
    mc.media_notas,
    COALESCE(mc.taxa_aprovacao_pct, 0.0) AS taxa_aprovacao_pct,
    COALESCE(mc.taxa_aprovacao_ponderada_pct, 0.0) AS taxa_aprovacao_ponderada_pct,
    COALESCE(mc.taxa_reprovacao_falta_pct, 0.0) AS taxa_reprovacao_falta_pct,
    COALESCE(mc.taxa_trancamento_pct, 0.0) AS taxa_trancamento_pct
FROM cursos c
LEFT JOIN alunos_por_curso ac ON ac.curso_id = c.id
LEFT JOIN matriculas_por_curso mc ON mc.curso_id = c.id;

CREATE VIEW vw_alunos_destaque AS
WITH cr_alunos AS (
    SELECT
        curso_id, curso_nome, aluno_id, aluno_nome, ano_ingresso,
        ROUND(SUM(nota * creditos) * 1.0 / SUM(creditos), 2) AS cr,
        SUM(CASE WHEN eh_aprovacao_efetiva = 1 THEN creditos ELSE 0 END) AS creditos_aprovados,
        ROUND(100.0 * SUM(CASE WHEN eh_aprovacao_efetiva = 1 THEN creditos ELSE 0 END) / SUM(creditos), 2) AS taxa_aprovacao_aluno_pct,
        ROUND(SUM(frequencia * creditos) * 1.0 / SUM(creditos), 2) AS media_frequencia
    FROM vw_ultimas_tentativas
    WHERE aluno_status IN ('ativo', 'concluido')
    GROUP BY curso_id, curso_nome, aluno_id, aluno_nome, ano_ingresso
    HAVING COUNT(*) >= 2
       AND SUM(creditos) >= 6
       AND (SUM(frequencia * creditos) * 1.0 / SUM(creditos)) >= 75.0
),
ranqueados AS (
    SELECT
        curso_id, curso_nome, aluno_id, aluno_nome, ano_ingresso,
        cr, creditos_aprovados, taxa_aprovacao_aluno_pct, media_frequencia,
        DENSE_RANK() OVER (
            PARTITION BY curso_id
            ORDER BY cr DESC, creditos_aprovados DESC, media_frequencia DESC
        ) AS posicao
    FROM cr_alunos
)
SELECT
    curso_id, curso_nome, aluno_id, aluno_nome, ano_ingresso,
    cr, creditos_aprovados, taxa_aprovacao_aluno_pct, media_frequencia, posicao
FROM ranqueados
WHERE posicao <= 3;

CREATE VIEW vw_disciplinas_gargalo AS
WITH por_aluno_disc AS (
    SELECT curso_id, disciplina_id, aluno_id, COUNT(*) AS tentativas_aluno
    FROM vw_matriculas_enriquecidas
    WHERE eh_finalizada = 1
    GROUP BY curso_id, disciplina_id, aluno_id
),
tentativas AS (
    SELECT
        curso_id, disciplina_id, disciplina_codigo, creditos,
        COUNT(*) AS tentativas_finalizadas,
        ROUND(100.0 * SUM(1 - eh_aprovacao_efetiva) / COUNT(*), 2) AS taxa_reprovacao_tentativas_pct
    FROM vw_matriculas_enriquecidas
    WHERE eh_finalizada = 1
    GROUP BY curso_id, disciplina_id, disciplina_codigo, creditos
    HAVING COUNT(*) >= 2
),
reincidentes AS (
    SELECT
        curso_id, disciplina_id,
        SUM(CASE WHEN tentativas_aluno >= 2 THEN 1 ELSE 0 END) AS alunos_reincidentes
    FROM por_aluno_disc
    GROUP BY curso_id, disciplina_id
),
finais AS (
    SELECT
        curso_id, disciplina_id,
        COUNT(*) AS alunos_distintos,
        ROUND(100.0 * SUM(1 - eh_aprovacao_efetiva) / COUNT(*), 2) AS taxa_reprovacao_final_pct
    FROM vw_ultimas_tentativas
    GROUP BY curso_id, disciplina_id
),
base AS (
    SELECT
        t.curso_id, t.disciplina_id, t.disciplina_codigo, t.creditos,
        t.tentativas_finalizadas, f.alunos_distintos,
        COALESCE(r.alunos_reincidentes, 0) AS alunos_reincidentes,
        t.taxa_reprovacao_tentativas_pct, f.taxa_reprovacao_final_pct,
        ROUND(100.0 * COALESCE(r.alunos_reincidentes, 0) / f.alunos_distintos, 2) AS taxa_reincidencia_pct
    FROM tentativas t
    JOIN finais f ON f.curso_id = t.curso_id AND f.disciplina_id = t.disciplina_id
    LEFT JOIN reincidentes r ON r.curso_id = t.curso_id AND r.disciplina_id = t.disciplina_id
),
com_indice AS (
    SELECT
        *,
        ROUND(0.50 * taxa_reprovacao_final_pct + 0.30 * taxa_reprovacao_tentativas_pct + 0.20 * taxa_reincidencia_pct, 2) AS indice_gargalo
    FROM base
)
SELECT
    curso_id, disciplina_id, disciplina_codigo, creditos,
    tentativas_finalizadas, alunos_distintos, alunos_reincidentes,
    taxa_reprovacao_tentativas_pct, taxa_reprovacao_final_pct, taxa_reincidencia_pct,
    indice_gargalo,
    DENSE_RANK() OVER (
        PARTITION BY curso_id
        ORDER BY indice_gargalo DESC, taxa_reprovacao_final_pct DESC, alunos_reincidentes DESC, disciplina_codigo ASC
    ) AS pos_gargalo
FROM com_indice;
