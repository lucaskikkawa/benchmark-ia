-- Os 5 empréstimos mais recentes de um leitor (:leitor).
-- O índice (leitor_id, data_emprestimo) entrega as linhas já na ordem; o JOIN usa a PK de livros.
SELECT li.titulo,
       e.data_emprestimo
FROM emprestimos e
JOIN livros li ON li.id = e.livro_id
WHERE e.leitor_id = :leitor
ORDER BY e.data_emprestimo DESC, e.id DESC
LIMIT 5;
