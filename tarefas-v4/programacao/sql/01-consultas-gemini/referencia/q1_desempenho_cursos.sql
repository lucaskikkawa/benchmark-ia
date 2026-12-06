WITH alunos_por_curso AS (
    SELECT
        curso_id,
        COUNT(*) FILTER (WHERE status = 'ativo') AS total_alunos_ativos
    FROM alunos
    GROUP BY curso_id
),
matriculas_por_curso AS (
    SELECT
        a.curso_id,
        ROUND(SUM(m.nota * d.creditos) * 1.0 / SUM(d.creditos), 2) AS media_notas,
        ROUND(100.0 * SUM(CASE WHEN m.status = 'aprovado' THEN 1 ELSE 0 END) / COUNT(*), 2) AS taxa_aprovacao_pct
    FROM matriculas m
    JOIN alunos a ON a.id = m.aluno_id
    JOIN disciplinas d ON d.id = m.disciplina_id
    WHERE m.status IN ('aprovado', 'reprovado')
      AND m.nota IS NOT NULL
    GROUP BY a.curso_id
)
SELECT
    c.id AS curso_id,
    c.nome AS curso_nome,
    COALESCE(ac.total_alunos_ativos, 0) AS total_alunos_ativos,
    mc.media_notas AS media_notas,
    COALESCE(mc.taxa_aprovacao_pct, 0.0) AS taxa_aprovacao_pct
FROM cursos c
LEFT JOIN alunos_por_curso ac ON ac.curso_id = c.id
LEFT JOIN matriculas_por_curso mc ON mc.curso_id = c.id
ORDER BY c.id ASC;
