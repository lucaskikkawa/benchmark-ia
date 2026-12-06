-- Os 5 empréstimos mais recentes de um leitor (:leitor).
SELECT (SELECT titulo FROM livros WHERE livros.id = e.livro_id) AS titulo,
       e.data_emprestimo
FROM emprestimos e
WHERE e.leitor_id = :leitor
ORDER BY e.data_emprestimo DESC, e.id DESC
LIMIT 5;
