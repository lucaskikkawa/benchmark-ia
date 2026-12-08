-- Os 5 livros mais emprestados de uma unidade (:unidade) entre :inicio e :fim ('AAAA-MM-DD',
-- os dois dias inclusive), com o número de leitores diferentes.
SELECT (SELECT titulo FROM livros WHERE livros.id = e.livro_id) AS titulo,
       COUNT(*) AS emprestimos,
       COUNT(DISTINCT e.leitor_id) AS leitores
FROM emprestimos e
WHERE date(e.data_emprestimo) BETWEEN :inicio AND :fim
  AND e.unidade_id = :unidade
GROUP BY e.livro_id
ORDER BY emprestimos DESC, leitores DESC, titulo, e.livro_id
LIMIT 5;
