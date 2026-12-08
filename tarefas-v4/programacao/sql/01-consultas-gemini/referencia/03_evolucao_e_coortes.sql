DROP VIEW IF EXISTS vw_evolucao_semestral;
DROP VIEW IF EXISTS vw_evasao_coortes;

CREATE VIEW vw_evolucao_semestral AS
WITH semestral AS (
    SELECT
        aluno_id, aluno_nome, curso_id, semestre, sem_idx,
        SUM(creditos) AS creditos_semestre,
        ROUND(SUM(nota * creditos) * 1.0 / SUM(creditos), 2) AS media_semestre
    FROM vw_matriculas_enriquecidas
    WHERE eh_finalizada = 1
    GROUP BY aluno_id, aluno_nome, curso_id, semestre, sem_idx
),
com_janelas AS (
    SELECT
        aluno_id, aluno_nome, curso_id, semestre, sem_idx,
        creditos_semestre, media_semestre,
        sem_idx - LAG(sem_idx) OVER (PARTITION BY aluno_id ORDER BY sem_idx ASC) AS semestres_desde_anterior,
        LAG(media_semestre) OVER (PARTITION BY aluno_id ORDER BY sem_idx ASC) AS media_anterior,
        ROUND(
            AVG(media_semestre) OVER (PARTITION BY aluno_id ORDER BY sem_idx ASC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW),
            2
        ) AS media_acumulada,
        CASE
            WHEN LAG(sem_idx, 2) OVER (PARTITION BY aluno_id ORDER BY sem_idx ASC) = sem_idx - 2
            THEN ROUND(AVG(media_semestre) OVER (PARTITION BY aluno_id ORDER BY sem_idx ASC ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2)
            ELSE NULL
        END AS media_movel_3
    FROM semestral
),
com_variacao AS (
    SELECT
        aluno_id, aluno_nome, curso_id, semestre, sem_idx,
        creditos_semestre, media_semestre, semestres_desde_anterior, media_anterior,
        CASE WHEN media_anterior IS NULL THEN NULL ELSE ROUND(media_semestre - media_anterior, 2) END AS variacao,
        media_acumulada, media_movel_3
    FROM com_janelas
),
com_tendencia AS (
    SELECT
        aluno_id, aluno_nome, curso_id, semestre, sem_idx,
        creditos_semestre, media_semestre, semestres_desde_anterior, media_anterior,
        variacao, media_acumulada, media_movel_3,
        CASE
            WHEN media_anterior IS NULL THEN 'inicial'
            WHEN variacao >= 0.5 THEN 'melhora'
            WHEN variacao <= -0.5 THEN 'queda'
            ELSE 'estavel'
        END AS tendencia
    FROM com_variacao
),
com_prev AS (
    SELECT
        *,
        LAG(tendencia) OVER (PARTITION BY aluno_id ORDER BY sem_idx ASC) AS tendencia_anterior
    FROM com_tendencia
),
com_blocos AS (
    SELECT
        *,
        SUM(
            CASE
                WHEN tendencia = 'queda' AND semestres_desde_anterior = 1 AND tendencia_anterior = 'queda'
                THEN 0 ELSE 1
            END
        ) OVER (PARTITION BY aluno_id ORDER BY sem_idx ASC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS bloco_queda
    FROM com_prev
)
SELECT
    aluno_id, aluno_nome, curso_id, semestre, sem_idx,
    creditos_semestre, media_semestre, semestres_desde_anterior, media_anterior,
    variacao, media_acumulada, media_movel_3, tendencia,
    CASE
        WHEN tendencia = 'queda'
        THEN ROW_NUMBER() OVER (PARTITION BY aluno_id, bloco_queda ORDER BY sem_idx ASC)
        ELSE 0
    END AS sequencia_quedas
FROM com_blocos;

CREATE VIEW vw_evasao_coortes AS
WITH historico_alunos AS (
    SELECT
        aluno_id,
        MAX(eh_aprovacao_efetiva) AS tem_aprovacao_efetiva,
        MAX(CASE WHEN eh_finalizada = 1 THEN ano_semestre END) AS ultimo_ano_finalizado
    FROM vw_matriculas_enriquecidas
    GROUP BY aluno_id
),
coortes AS (
    SELECT
        c.id AS curso_id,
        TRIM(c.nome) AS curso_nome,
        a.ano_ingresso,
        COUNT(*) AS total_coorte,
        SUM(CASE WHEN a.status = 'evadido' THEN 1 ELSE 0 END) AS evadidos,
        SUM(CASE WHEN a.status = 'evadido' AND COALESCE(h.tem_aprovacao_efetiva, 0) = 0 THEN 1 ELSE 0 END) AS evadidos_sem_aprovacao,
        SUM(
            CASE
                WHEN a.status = 'evadido'
                 AND (h.ultimo_ano_finalizado IS NULL OR h.ultimo_ano_finalizado <= a.ano_ingresso)
                THEN 1 ELSE 0
            END
        ) AS evadidos_precoce,
        ROUND(100.0 * SUM(CASE WHEN a.status = 'evadido' THEN 1 ELSE 0 END) / COUNT(*), 2) AS taxa_evasao_pct
    FROM alunos a
    JOIN cursos c ON c.id = a.curso_id
    LEFT JOIN historico_alunos h ON h.aluno_id = a.id
    WHERE a.status <> 'transferido'
    GROUP BY c.id, TRIM(c.nome), a.ano_ingresso
),
com_media_curso AS (
    SELECT
        curso_id, curso_nome, ano_ingresso, total_coorte, evadidos,
        evadidos_sem_aprovacao, evadidos_precoce, taxa_evasao_pct,
        ROUND(AVG(taxa_evasao_pct) OVER (PARTITION BY curso_id), 2) AS media_evasao_curso_pct
    FROM coortes
)
SELECT
    curso_id, curso_nome, ano_ingresso, total_coorte, evadidos,
    evadidos_sem_aprovacao, evadidos_precoce, taxa_evasao_pct, media_evasao_curso_pct,
    ROUND(taxa_evasao_pct - media_evasao_curso_pct, 2) AS delta_curso_pp,
    CASE WHEN taxa_evasao_pct > media_evasao_curso_pct THEN 1 ELSE 0 END AS acima_media_curso
FROM com_media_curso;
