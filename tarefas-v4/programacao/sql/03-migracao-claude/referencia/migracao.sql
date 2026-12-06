-- Migração da bilhetagem: normaliza linhas, tarifa em centavos e data ISO.
BEGIN;

ALTER TABLE viagens RENAME TO viagens_antiga;

CREATE TABLE linhas (
    id     INTEGER PRIMARY KEY,
    codigo TEXT NOT NULL UNIQUE,
    nome   TEXT NOT NULL
);

CREATE TABLE viagens (
    id              INTEGER PRIMARY KEY,
    cartao          TEXT NOT NULL,
    linha_id        INTEGER NOT NULL REFERENCES linhas(id),
    tarifa_centavos INTEGER NOT NULL CHECK (tarifa_centavos >= 0),
    momento         TEXT NOT NULL   -- 'AAAA-MM-DD HH:MM'
);

-- Código antes do primeiro ' - ', nome depois; nome da viagem de menor id por código.
CREATE TEMP TABLE linha_por_viagem AS
SELECT id,
       trim(substr(linha, 1, instr(linha, ' - ') - 1)) AS codigo,
       trim(substr(linha, instr(linha, ' - ') + 3))    AS nome
FROM viagens_antiga;

INSERT INTO linhas (codigo, nome)
SELECT codigo,
       (SELECT l2.nome FROM linha_por_viagem l2 WHERE l2.codigo = l1.codigo ORDER BY l2.id LIMIT 1)
FROM linha_por_viagem l1
GROUP BY codigo
ORDER BY codigo;

INSERT INTO viagens (id, cartao, linha_id, tarifa_centavos, momento)
SELECT v.id,
       trim(v.cartao),
       l.id,
       CAST(replace(replace(replace(v.tarifa, 'R$', ''), ',', ''), ' ', '') AS INTEGER),
       substr(v.data_hora, 7, 4) || '-' || substr(v.data_hora, 4, 2) || '-' || substr(v.data_hora, 1, 2)
           || ' ' || substr(v.data_hora, 12, 5)
FROM viagens_antiga v
JOIN linha_por_viagem lv ON lv.id = v.id
JOIN linhas l ON l.codigo = lv.codigo;

DROP TABLE linha_por_viagem;
DROP TABLE viagens_antiga;

CREATE INDEX idx_viagens_cartao_momento ON viagens (cartao, momento);

COMMIT;
