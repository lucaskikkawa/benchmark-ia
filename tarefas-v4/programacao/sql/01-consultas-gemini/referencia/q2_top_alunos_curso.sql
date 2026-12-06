WITH cr_alunos AS (
    SELECT
        a.curso_id,
        c.nome AS curso_nome,
        a.id AS aluno_id,
        a.nome AS aluno_nome,
        ROUND(SUM(m.nota * d.creditos) * 1.0 / SUM(d.creditos), 2) AS cr
    FROM alunos a
    JOIN cursos c ON c.id = a.curso_id
    JOIN matriculas m ON m.aluno_id = a.id
    JOIN disciplinas d ON d.id = m.disciplina_id
    WHERE m.status IN ('aprovado', 'reprovado')
      AND m.nota IS NOT NULL
    GROUP BY a.curso_id, c.nome, a.id, a.nome
    HAVING COUNT(*) >= 2
),
ranqueado AS (
    SELECT
        curso_id,
        curso_nome,
        aluno_id,
        aluno_nome,
        cr,
        DENSE_RANK() OVER (PARTITION BY curso_id ORDER BY cr DESC) AS posicao
    FROM cr_alunos
)
SELECT
    curso_id,
    curso_nome,
    aluno_id,
    aluno_nome,
    cr,
    posicao
FROM ranqueado
WHERE posicao <= 3
ORDER BY curso_id ASC, posicao ASC, aluno_id ASC;
