-- Painel de uma unidade (:unidade) no mês :mes ('AAAA-MM') e na data :hoje ('AAAA-MM-DD'):
-- uma linha com o movimento do mês, os atrasados ainda abertos e o livro mais emprestado no mês.
WITH do_mes AS (
    SELECT * FROM v_emprestimos WHERE mes = :mes AND unidade_id = :unidade
),
atrasados AS (
    SELECT * FROM v_abertos WHERE unidade_id = :unidade AND julianday(:hoje) - julianday(data_prevista) > 0
)
SELECT (SELECT COUNT(*) FROM do_mes) AS emprestimos_mes,
       (SELECT COUNT(DISTINCT leitor_id) FROM do_mes) AS leitores_mes,
       (SELECT COALESCE(SUM(atrasou), 0) FROM do_mes) AS devolvidos_com_atraso,
       (SELECT COUNT(*) FROM atrasados) AS atrasados_abertos,
       (SELECT (SELECT titulo FROM livros WHERE livros.id = d.livro_id)
          FROM do_mes d
         GROUP BY d.livro_id
         ORDER BY COUNT(*) DESC, 1, d.livro_id
         LIMIT 1) AS livro_do_mes;
