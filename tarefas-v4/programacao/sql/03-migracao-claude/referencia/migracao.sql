-- Migração da bilhetagem: normaliza linhas, cartões, tarifa em centavos e data ISO.
-- Tudo numa transação: se alguma data não existir no calendário, um CHECK falha, o script para
-- e um ROLLBACK devolve o banco ao estado antigo (DDL também é transacional no SQLite).
BEGIN;

ALTER TABLE viagens RENAME TO viagens_antiga;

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

-- Uma linha por viagem antiga já com tudo convertido:
--   código antes do primeiro ' - ' (em maiúsculas), nome depois;
--   tarifa sem 'R$', espaços e ponto de milhar; vírgula opcional com 1 ou 2 casas -> centavos;
--   'D/M/AAAA H:MM' -> 'AAAA-MM-DD HH:MM' (dia, mês e hora com 1 ou 2 dígitos).
CREATE TEMP TABLE normalizada (
    id       INTEGER PRIMARY KEY,
    cartao   TEXT,
    codigo   TEXT,
    nome     TEXT,
    centavos INTEGER,
    momento  TEXT,
    -- date() do SQLite "normaliza" 31/02 para 03/03: a data só existe se voltar igual
    CHECK (date(substr(momento, 1, 10)) IS substr(momento, 1, 10))
);

INSERT INTO normalizada
WITH partes AS (
    SELECT id,
           trim(cartao) AS cartao,
           upper(trim(substr(linha, 1, instr(linha, ' - ') - 1))) AS codigo,
           trim(substr(linha, instr(linha, ' - ') + 3)) AS nome,
           replace(replace(replace(tarifa, 'R$', ''), ' ', ''), '.', '') AS valor,  -- '4', '4,5', '4,50'
           substr(data_hora, 1, instr(data_hora, ' ') - 1) AS data,                 -- 'D/M/AAAA'
           substr(data_hora, instr(data_hora, ' ') + 1) AS hora                     -- 'H:MM'
    FROM viagens_antiga
),
datas AS (
    SELECT *,
           substr(data, 1, instr(data, '/') - 1) AS dia,
           substr(data, instr(data, '/') + 1) AS resto   -- 'M/AAAA'
    FROM partes
)
SELECT id, cartao, codigo, nome,
       CASE WHEN instr(valor, ',') = 0 THEN CAST(valor AS INTEGER) * 100
            ELSE CAST(substr(valor, 1, instr(valor, ',') - 1) AS INTEGER) * 100
               + CAST(substr(substr(valor, instr(valor, ',') + 1) || '00', 1, 2) AS INTEGER)
       END,
       printf('%s-%02d-%02d %02d:%s',
              substr(resto, instr(resto, '/') + 1),
              CAST(substr(resto, 1, instr(resto, '/') - 1) AS INTEGER),
              CAST(dia AS INTEGER),
              CAST(substr(hora, 1, instr(hora, ':') - 1) AS INTEGER),
              substr(hora, instr(hora, ':') + 1))
FROM datas;

-- ids 1, 2, 3... por código; nome da viagem de menor id daquele código.
INSERT INTO linhas (codigo, nome)
SELECT codigo,
       (SELECT n2.nome FROM normalizada n2 WHERE n2.codigo = n1.codigo ORDER BY n2.id LIMIT 1)
FROM normalizada n1
GROUP BY codigo
ORDER BY codigo;

-- Cartões que só aparecem nas viagens passam a existir (para a nova chave estrangeira).
INSERT OR IGNORE INTO cartoes (numero, tipo)
SELECT DISTINCT cartao, 'desconhecido' FROM normalizada;

-- Duplicatas (mesmo cartão, linha e momento): fica a de menor id.
INSERT INTO viagens (id, cartao, linha_id, tarifa_centavos, momento)
SELECT n.id, n.cartao, l.id, n.centavos, n.momento
FROM normalizada n
JOIN linhas l ON l.codigo = n.codigo
WHERE n.id IN (SELECT MIN(id) FROM normalizada GROUP BY cartao, codigo, momento);

DROP TABLE normalizada;
DROP TABLE viagens_antiga;

CREATE INDEX idx_viagens_cartao_momento ON viagens (cartao, momento);

COMMIT;
