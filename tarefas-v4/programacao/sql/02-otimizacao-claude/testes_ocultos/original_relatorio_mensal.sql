-- Leitores de uma unidade com empréstimos feitos em um mês (:unidade, :mes = 'AAAA-MM').
SELECT l.nome AS leitor,
       COUNT(*) AS emprestimos,
       SUM(CASE WHEN e.devolvido_em > e.data_prevista THEN 1 ELSE 0 END) AS devolvidos_com_atraso
FROM emprestimos e
JOIN leitores l ON l.id = e.leitor_id
WHERE strftime('%Y-%m', e.data_emprestimo) = :mes
  AND e.unidade_id = :unidade
GROUP BY l.id
ORDER BY emprestimos DESC, leitor, l.id;
