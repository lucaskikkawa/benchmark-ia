SELECT
    c.id AS curso_id,
    c.nome AS curso_nome,
    a.ano_ingresso,
    COUNT(*) AS total_coorte,
    SUM(CASE WHEN a.status = 'evadido' THEN 1 ELSE 0 END) AS evadidos,
    ROUND(100.0 * SUM(CASE WHEN a.status = 'evadido' THEN 1 ELSE 0 END) / COUNT(*), 2) AS taxa_evasao_pct
FROM alunos a
JOIN cursos c ON c.id = a.curso_id
WHERE a.status <> 'transferido'
GROUP BY c.id, c.nome, a.ano_ingresso
ORDER BY taxa_evasao_pct DESC, c.id ASC, a.ano_ingresso ASC;
