-- Empréstimos ainda não devolvidos de uma unidade (:unidade) com mais de :min_dias dias de
-- atraso em :hoje ('AAAA-MM-DD').
-- julianday(:hoje) - julianday(prevista) > :min_dias <=> prevista < date(:hoje, '-N days'), e
-- datas ISO comparam como texto: o filtro vira intervalo no índice parcial
-- (unidade_id, data_prevista) WHERE devolvido_em IS NULL.
SELECT e.id,
       l.nome AS leitor,
       CAST(julianday(:hoje) - julianday(e.data_prevista) AS INTEGER) AS dias_atraso
FROM emprestimos e
JOIN leitores l ON l.id = e.leitor_id
WHERE e.unidade_id = :unidade
  AND e.devolvido_em IS NULL
  AND e.data_prevista < date(:hoje, '-' || :min_dias || ' days')
ORDER BY e.data_prevista, e.id;
