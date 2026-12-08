DROP VIEW IF EXISTS vw_ultimas_tentativas;
DROP VIEW IF EXISTS vw_matriculas_enriquecidas;

CREATE VIEW vw_matriculas_enriquecidas AS
WITH normalizadas AS (
    SELECT
        m.id AS matricula_id,
        a.id AS aluno_id,
        TRIM(a.nome) AS aluno_nome,
        a.status AS aluno_status,
        a.ano_ingresso,
        c.id AS curso_id,
        TRIM(c.nome) AS curso_nome,
        TRIM(c.area) AS curso_area,
        d.id AS disciplina_id,
        UPPER(TRIM(d.codigo)) AS disciplina_codigo,
        d.creditos,
        TRIM(m.semestre) AS semestre,
        m.nota,
        m.frequencia,
        m.status AS matricula_status
    FROM matriculas m
    JOIN alunos a ON a.id = m.aluno_id
    JOIN cursos c ON c.id = a.curso_id
    JOIN disciplinas d ON d.id = m.disciplina_id
)
SELECT
    matricula_id, aluno_id, aluno_nome, aluno_status, ano_ingresso,
    curso_id, curso_nome, curso_area, disciplina_id, disciplina_codigo,
    creditos, semestre,
    CAST(SUBSTR(semestre, 1, 4) AS INTEGER) AS ano_semestre,
    CAST(SUBSTR(semestre, 1, 4) AS INTEGER) * 2
        + (CAST(SUBSTR(semestre, 6, 1) AS INTEGER) - 1) AS sem_idx,
    nota, frequencia, matricula_status,
    CASE WHEN matricula_status IN ('aprovado', 'reprovado') AND nota IS NOT NULL THEN 1 ELSE 0 END AS eh_finalizada,
    CASE WHEN matricula_status = 'aprovado' AND nota IS NOT NULL AND frequencia >= 75.0 THEN 1 ELSE 0 END AS eh_aprovacao_efetiva,
    CASE WHEN matricula_status IN ('aprovado', 'reprovado') AND nota IS NOT NULL AND frequencia < 75.0 THEN 1 ELSE 0 END AS eh_reprovacao_falta,
    CASE WHEN matricula_status = 'trancado' THEN 1 ELSE 0 END AS eh_trancada
FROM normalizadas;

CREATE VIEW vw_ultimas_tentativas AS
WITH ranqueadas AS (
    SELECT
        matricula_id, aluno_id, aluno_nome, aluno_status, ano_ingresso,
        curso_id, curso_nome, disciplina_id, disciplina_codigo,
        creditos, semestre, sem_idx, nota, frequencia,
        eh_aprovacao_efetiva, eh_reprovacao_falta,
        ROW_NUMBER() OVER (
            PARTITION BY aluno_id, disciplina_id
            ORDER BY sem_idx DESC, matricula_id DESC
        ) AS rn
    FROM vw_matriculas_enriquecidas
    WHERE eh_finalizada = 1
)
SELECT
    matricula_id, aluno_id, aluno_nome, aluno_status, ano_ingresso,
    curso_id, curso_nome, disciplina_id, disciplina_codigo,
    creditos, semestre, sem_idx, nota, frequencia,
    eh_aprovacao_efetiva, eh_reprovacao_falta
FROM ranqueadas
WHERE rn = 1;
