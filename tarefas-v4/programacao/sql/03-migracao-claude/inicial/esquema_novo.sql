-- Esquema DESEJADO após a migração (referência; o esquema da tabela cartoes não muda).
CREATE TABLE linhas (
    id     INTEGER PRIMARY KEY,
    codigo TEXT NOT NULL UNIQUE,
    nome   TEXT NOT NULL
);

CREATE TABLE viagens (
    id              INTEGER PRIMARY KEY,
    cartao          TEXT NOT NULL REFERENCES cartoes(numero),
    linha_id        INTEGER NOT NULL REFERENCES linhas(id),
    tarifa_centavos INTEGER NOT NULL CHECK (tarifa_centavos >= 0),
    momento         TEXT NOT NULL   -- 'AAAA-MM-DD HH:MM'
);

CREATE INDEX idx_viagens_cartao_momento ON viagens (cartao, momento);
