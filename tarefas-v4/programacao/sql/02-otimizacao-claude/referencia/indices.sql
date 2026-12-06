-- Relatório mensal: igualdade na unidade + intervalo de datas.
CREATE INDEX idx_emprestimos_unidade_data ON emprestimos (unidade_id, data_emprestimo);
-- Últimos do leitor: igualdade no leitor e já ordenado por data (rowid vem no fim do índice).
CREATE INDEX idx_emprestimos_leitor_data ON emprestimos (leitor_id, data_emprestimo);
