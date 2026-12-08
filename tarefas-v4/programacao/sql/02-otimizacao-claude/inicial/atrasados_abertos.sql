-- Empréstimos ainda não devolvidos de uma unidade (:unidade) com mais de :min_dias dias de
-- atraso em :hoje ('AAAA-MM-DD'); :min_dias é um inteiro >= 0 (0 = qualquer atraso).
SELECT e.id,
       (SELECT nome FROM leitores WHERE leitores.id = e.leitor_id) AS leitor,
       CAST(julianday(:hoje) - julianday(e.data_prevista) AS INTEGER) AS dias_atraso
FROM emprestimos e
WHERE e.devolvido_em IS NULL
  AND julianday(:hoje) - julianday(e.data_prevista) > :min_dias
  AND e.unidade_id = :unidade
ORDER BY e.data_prevista, e.id;
