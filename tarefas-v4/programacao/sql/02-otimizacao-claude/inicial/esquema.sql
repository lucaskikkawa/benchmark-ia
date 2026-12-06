-- Rede de bibliotecas municipais (SQLite). Não altere este arquivo.
CREATE TABLE unidades (
    id   INTEGER PRIMARY KEY,
    nome TEXT NOT NULL
);

CREATE TABLE leitores (
    id   INTEGER PRIMARY KEY,
    nome TEXT NOT NULL
);

CREATE TABLE livros (
    id     INTEGER PRIMARY KEY,
    titulo TEXT NOT NULL
);

-- Datas no formato 'AAAA-MM-DD'. devolvido_em NULL = ainda não devolvido.
CREATE TABLE emprestimos (
    id              INTEGER PRIMARY KEY,
    unidade_id      INTEGER NOT NULL REFERENCES unidades(id),
    leitor_id       INTEGER NOT NULL REFERENCES leitores(id),
    livro_id        INTEGER NOT NULL REFERENCES livros(id),
    data_emprestimo TEXT NOT NULL,
    data_prevista   TEXT NOT NULL,
    devolvido_em    TEXT
);
