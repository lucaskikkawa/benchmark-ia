-- Painel de uma unidade (:unidade) no mês :mes ('AAAA-MM') e na data :hoje ('AAAA-MM-DD').
-- Filtros sobre colunas cruas (intervalo do mês e prevista < :hoje) em vez de mes = :mes e
-- julianday(...): as views achatadas levam o filtro ao índice COVERING (unidade_id,
-- data_emprestimo, ...) e ao índice parcial dos abertos (unidade_id, data_prevista).
WITH do_mes AS (
    SELECT leitor_id, livro_id, atrasou
      FROM v_emprestimos
     WHERE unidade_id = :unidade
       AND data_emprestimo >= :mes || '-01'
       AND data_emprestimo < date(:mes || '-01', '+1 month')
),
atrasados AS (
    SELECT id FROM v_abertos WHERE unidade_id = :unidade AND data_prevista < :hoje
)
SELECT (SELECT COUNT(*) FROM do_mes) AS emprestimos_mes,
       (SELECT COUNT(DISTINCT leitor_id) FROM do_mes) AS leitores_mes,
       (SELECT COALESCE(SUM(atrasou), 0) FROM do_mes) AS devolvidos_com_atraso,
       (SELECT COUNT(*) FROM atrasados) AS atrasados_abertos,
       (SELECT li.titulo
          FROM do_mes d
          JOIN livros li ON li.id = d.livro_id
         GROUP BY d.livro_id
         ORDER BY COUNT(*) DESC, li.titulo, d.livro_id
         LIMIT 1) AS livro_do_mes;
