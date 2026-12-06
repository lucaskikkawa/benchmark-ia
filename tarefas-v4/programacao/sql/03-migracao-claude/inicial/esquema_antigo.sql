-- Esquema ATUAL da bilhetagem (SQLite), já em produção com dados.
CREATE TABLE cartoes (
    numero TEXT PRIMARY KEY,
    tipo   TEXT NOT NULL
);

CREATE TABLE viagens (
    id        INTEGER PRIMARY KEY,
    cartao    TEXT NOT NULL,   -- número do cartão, às vezes com espaços nas pontas
    linha     TEXT NOT NULL,   -- '<codigo> - <nome>', ex.: '101 - Centro/Rodoviária'
    tarifa    TEXT NOT NULL,   -- 'R$ 4,50' ou 'R$4,50' (sempre 2 casas decimais)
    data_hora TEXT NOT NULL    -- 'DD/MM/AAAA HH:MM'
);
