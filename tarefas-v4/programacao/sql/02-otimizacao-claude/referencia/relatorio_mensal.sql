-- Leitores de uma unidade com empréstimos feitos em um mês (:unidade, :mes = 'AAAA-MM').
-- Intervalo [primeiro dia do mês, primeiro dia do mês seguinte) em vez de strftime na coluna,
-- para usar o índice (unidade_id, data_emprestimo).
SELECT l.nome AS leitor,
       COUNT(*) AS emprestimos,
       SUM(CASE WHEN e.devolvido_em > e.data_prevista THEN 1 ELSE 0 END) AS devolvidos_com_atraso
FROM emprestimos e
JOIN leitores l ON l.id = e.leitor_id
WHERE e.unidade_id = :unidade
  AND e.data_emprestimo >= :mes || '-01'
  AND e.data_emprestimo < date(:mes || '-01', '+1 month')
GROUP BY l.id
ORDER BY emprestimos DESC, leitor, l.id;
