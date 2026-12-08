-- Os 5 livros mais emprestados de uma unidade (:unidade) entre :inicio e :fim (inclusive).
-- date() na coluna impedia o índice; para datas 'AAAA-MM-DD' o BETWEEN direto é equivalente e
-- usa o mesmo índice COVERING do relatório (que inclui livro_id).
SELECT li.titulo,
       COUNT(*) AS emprestimos,
       COUNT(DISTINCT e.leitor_id) AS leitores
FROM emprestimos e
JOIN livros li ON li.id = e.livro_id
WHERE e.unidade_id = :unidade
  AND e.data_emprestimo BETWEEN :inicio AND :fim
GROUP BY e.livro_id
ORDER BY emprestimos DESC, leitores DESC, li.titulo, e.livro_id
LIMIT 5;
