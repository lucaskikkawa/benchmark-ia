-- Relatório mensal e livros populares: igualdade na unidade + intervalo de datas; as demais
-- colunas usadas pelas duas consultas (leitor, livro, prevista, devolução) vão no fim para o
-- índice ser COVERING em ambas (limite de 3 índices).
CREATE INDEX idx_emprestimos_unidade_data ON emprestimos (unidade_id, data_emprestimo, leitor_id, livro_id, data_prevista, devolvido_em);
-- Últimos do leitor: igualdade no leitor e já ordenado por data (rowid vem no fim do índice).
CREATE INDEX idx_emprestimos_leitor_data ON emprestimos (leitor_id, data_emprestimo);
-- Atrasados abertos: índice parcial só com os não devolvidos, ordenado pela data prevista.
CREATE INDEX idx_emprestimos_abertos ON emprestimos (unidade_id, data_prevista) WHERE devolvido_em IS NULL;
