-- Views usadas pelo painel. Contrato: mesmos nomes, colunas e linhas.
-- Views simples (sem agregação) são "achatadas" pelo SQLite: um filtro sobre colunas cruas
-- (unidade_id, data_emprestimo, data_prevista) chega ao índice da tabela.
CREATE VIEW v_emprestimos AS
SELECT e.id, e.unidade_id, e.leitor_id, e.livro_id, e.data_emprestimo, e.data_prevista, e.devolvido_em,
       strftime('%Y-%m', e.data_emprestimo) AS mes,
       CASE WHEN e.devolvido_em > e.data_prevista THEN 1 ELSE 0 END AS atrasou
FROM emprestimos e;

-- Empréstimos ainda não devolvidos. "devolvido_em IS NULL" (em vez de coalesce(...) = '', que
-- dá o mesmo resultado para dados válidos) permite usar o índice parcial WHERE devolvido_em IS NULL.
CREATE VIEW v_abertos AS
SELECT * FROM v_emprestimos WHERE devolvido_em IS NULL;
