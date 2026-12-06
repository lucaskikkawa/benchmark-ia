PRAGMA foreign_keys = ON;

CREATE TABLE cursos (
    id INTEGER PRIMARY KEY,
    nome TEXT NOT NULL,
    area TEXT NOT NULL
);

CREATE TABLE alunos (
    id INTEGER PRIMARY KEY,
    nome TEXT NOT NULL,
    curso_id INTEGER NOT NULL REFERENCES cursos(id),
    ano_ingresso INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('ativo', 'concluido', 'evadido', 'transferido'))
);

CREATE TABLE disciplinas (
    id INTEGER PRIMARY KEY,
    codigo TEXT NOT NULL UNIQUE,
    nome TEXT NOT NULL,
    creditos INTEGER NOT NULL CHECK (creditos > 0)
);

CREATE TABLE matriculas (
    id INTEGER PRIMARY KEY,
    aluno_id INTEGER NOT NULL REFERENCES alunos(id),
    disciplina_id INTEGER NOT NULL REFERENCES disciplinas(id),
    semestre TEXT NOT NULL,
    nota REAL,
    frequencia REAL NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('aprovado', 'reprovado', 'trancado'))
);
