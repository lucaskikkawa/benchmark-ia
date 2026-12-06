WITH semestral AS (
    SELECT
        a.id AS aluno_id,
        a.nome AS aluno_nome,
        m.semestre,
        ROUND(SUM(m.nota * d.creditos) * 1.0 / SUM(d.creditos), 2) AS media_semestre
    FROM matriculas m
    JOIN alunos a ON a.id = m.aluno_id
    JOIN disciplinas d ON d.id = m.disciplina_id
    WHERE m.status IN ('aprovado', 'reprovado')
      AND m.nota IS NOT NULL
    GROUP BY a.id, a.nome, m.semestre
),
com_lag AS (
    SELECT
        aluno_id,
        aluno_nome,
        semestre,
        media_semestre,
        LAG(media_semestre) OVER (PARTITION BY aluno_id ORDER BY semestre ASC) AS media_anterior,
        ROUND(
            AVG(media_semestre) OVER (
                PARTITION BY aluno_id
                ORDER BY semestre ASC
                ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
            ),
            2
        ) AS media_acumulada
    FROM semestral
)
SELECT
    aluno_id,
    aluno_nome,
    semestre,
    media_semestre,
    media_anterior,
    CASE
        WHEN media_anterior IS NULL THEN NULL
        ELSE ROUND(media_semestre - media_anterior, 2)
    END AS variacao,
    media_acumulada
FROM com_lag
ORDER BY aluno_id ASC, semestre ASC;
