PRAGMA foreign_keys = ON;

CREATE TABLE unidades (
    id INTEGER PRIMARY KEY,
    nome TEXT NOT NULL,
    cidade TEXT NOT NULL
);

CREATE TABLE medicos (
    id INTEGER PRIMARY KEY,
    nome TEXT NOT NULL,
    especialidade TEXT NOT NULL
);

CREATE TABLE atendimentos (
    id INTEGER PRIMARY KEY,
    unidade_id INTEGER NOT NULL REFERENCES unidades(id),
    medico_id INTEGER NOT NULL REFERENCES medicos(id),
    paciente_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('concluido', 'cancelado', 'em_andamento')),
    data_atendimento TEXT NOT NULL,
    duracao_min INTEGER NOT NULL,
    custo_centavos INTEGER NOT NULL
);

CREATE TABLE exames (
    id INTEGER PRIMARY KEY,
    atendimento_id INTEGER NOT NULL REFERENCES atendimentos(id),
    tipo TEXT NOT NULL,
    custo_centavos INTEGER NOT NULL,
    urgente INTEGER NOT NULL CHECK (urgente IN (0, 1))
);
