CREATE TEMP TABLE entrada_migracao (
    id INTEGER PRIMARY KEY,
    email TEXT NOT NULL,
    total_centavos INTEGER NOT NULL
);

INSERT INTO temp.entrada_migracao (id, email, total_centavos)
SELECT id, email, total_centavos FROM pedidos;

CREATE TEMP TABLE emails_migracao (
    id INTEGER PRIMARY KEY,
    normalizado TEXT NOT NULL,
    canonico TEXT NOT NULL,
    dominio TEXT NOT NULL,
    total_centavos INTEGER NOT NULL
);

WITH limpos AS (
    SELECT
        id,
        LOWER(TRIM(email, CHAR(32, 9, 13, 10))) AS email,
        total_centavos
    FROM temp.entrada_migracao
),
partes AS (
    SELECT
        id,
        email,
        SUBSTR(email, 1, INSTR(email, '@') - 1) AS local,
        SUBSTR(email, INSTR(email, '@') + 1) AS dominio,
        total_centavos
    FROM limpos
),
aliases AS (
    SELECT
        id,
        email,
        local,
        dominio,
        INSTR(local, '+') AS inicio_sufixo,
        total_centavos
    FROM partes
)
INSERT INTO temp.emails_migracao (
    id,
    normalizado,
    canonico,
    dominio,
    total_centavos
)
SELECT
    id,
    email,
    CASE
        WHEN dominio = 'exemplo.com' AND inicio_sufixo > 1
        THEN SUBSTR(local, 1, inicio_sufixo - 1) || '@' || dominio
        ELSE email
    END,
    dominio,
    total_centavos
FROM aliases;

CREATE INDEX temp.idx_emails_migracao_canonico
ON emails_migracao (canonico);
