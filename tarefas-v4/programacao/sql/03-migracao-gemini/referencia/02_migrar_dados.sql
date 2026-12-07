BEGIN TRANSACTION;

CREATE TEMP TABLE _linhas_normalizadas (
    id INTEGER PRIMARY KEY,
    codigo TEXT NOT NULL CHECK (LENGTH(codigo) > 0),
    cliente_nome TEXT NOT NULL CHECK (LENGTH(cliente_nome) > 0),
    telefone TEXT CHECK (
        telefone IS NULL
        OR (LENGTH(telefone) BETWEEN 8 AND 13 AND telefone NOT GLOB '*[^0-9]*')
    ),
    prato TEXT NOT NULL CHECK (LENGTH(prato) > 0),
    categoria TEXT NOT NULL CHECK (LENGTH(categoria) > 0),
    status TEXT NOT NULL CHECK (status IN ('aberto', 'em_preparo', 'entregue', 'cancelado')),
    criado_em TEXT NOT NULL CHECK (
        LENGTH(criado_em) = 19
        AND criado_em GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9] [0-9][0-9]:[0-9][0-9]:[0-9][0-9]'
        AND SUBSTR(criado_em, 12, 2) <= '23'
        AND datetime(criado_em) IS criado_em
    ),
    quantidade INTEGER NOT NULL CHECK (quantidade > 0),
    preco_centavos INTEGER NOT NULL CHECK (preco_centavos >= 0)
);

WITH limpos AS (
    SELECT
        id,
        UPPER(TRIM(codigo_pedido)) AS codigo,
        TRIM(cliente_nome) AS cliente_nome,
        NULLIF(
            REPLACE(REPLACE(REPLACE(REPLACE(REPLACE(REPLACE(
                COALESCE(cliente_telefone, ''), ' ', ''), '-', ''), '(', ''), ')', ''), '.', ''), '+', ''),
            ''
        ) AS tel_bruto,
        TRIM(prato_nome) AS prato,
        TRIM(categoria) AS categoria,
        CASE LOWER(TRIM(status))
            WHEN 'novo' THEN 'aberto'
            WHEN 'preparando' THEN 'em_preparo'
            WHEN 'finalizado' THEN 'entregue'
            ELSE LOWER(TRIM(status))
        END AS status,
        TRIM(criado_em) AS criado_em,
        quantidade,
        REPLACE(
            CASE
                WHEN LOWER(TRIM(preco_unitario_texto)) GLOB 'r$*' THEN SUBSTR(TRIM(preco_unitario_texto), 3)
                ELSE TRIM(preco_unitario_texto)
            END,
            ' ', ''
        ) AS preco_limpo
    FROM pedidos_v1
),
partes AS (
    SELECT
        id, codigo, cliente_nome, prato, categoria, status, criado_em, quantidade,
        CASE
            WHEN tel_bruto IS NULL THEN NULL
            WHEN SUBSTR(tel_bruto, 1, 2) = '55' AND LENGTH(tel_bruto) IN (12, 13) THEN SUBSTR(tel_bruto, 3)
            ELSE tel_bruto
        END AS telefone,
        CASE
            WHEN INSTR(preco_limpo, ',') > 0 THEN
                CASE
                    WHEN INSTR(SUBSTR(preco_limpo, INSTR(preco_limpo, ',') + 1), ',') > 0 THEN NULL
                    ELSE REPLACE(SUBSTR(preco_limpo, 1, INSTR(preco_limpo, ',') - 1), '.', '')
                END
            WHEN INSTR(preco_limpo, '.') > 0 THEN
                CASE
                    WHEN INSTR(SUBSTR(preco_limpo, INSTR(preco_limpo, '.') + 1), '.') > 0 THEN NULL
                    ELSE SUBSTR(preco_limpo, 1, INSTR(preco_limpo, '.') - 1)
                END
            ELSE preco_limpo
        END AS raw_int,
        CASE
            WHEN INSTR(preco_limpo, ',') > 0 THEN SUBSTR(preco_limpo, INSTR(preco_limpo, ',') + 1)
            WHEN INSTR(preco_limpo, '.') > 0 THEN SUBSTR(preco_limpo, INSTR(preco_limpo, '.') + 1)
            ELSE ''
        END AS raw_frac
    FROM limpos
)
INSERT INTO _linhas_normalizadas (
    id, codigo, cliente_nome, telefone, prato, categoria, status, criado_em, quantidade, preco_centavos
)
SELECT
    id, codigo, cliente_nome, telefone, prato, categoria, status, criado_em, quantidade,
    CASE
        WHEN raw_int IS NULL OR LENGTH(raw_int) = 0 OR raw_int GLOB '*[^0-9]*'
          OR LENGTH(raw_frac) > 2 OR raw_frac GLOB '*[^0-9]*'
        THEN NULL
        ELSE CAST(raw_int AS INTEGER) * 100
           + CASE WHEN LENGTH(raw_frac) = 0 THEN 0 ELSE CAST(SUBSTR(raw_frac || '00', 1, 2) AS INTEGER) END
    END AS preco_centavos
FROM partes;

INSERT INTO clientes (nome, telefone)
SELECT DISTINCT cliente_nome, telefone
FROM _linhas_normalizadas;

WITH pratos_ordenados AS (
    SELECT
        prato, categoria, preco_centavos,
        ROW_NUMBER() OVER (PARTITION BY prato ORDER BY criado_em DESC, id DESC) AS rn
    FROM _linhas_normalizadas
)
INSERT INTO itens_cardapio (nome, categoria, preco_atual_centavos)
SELECT prato, categoria, preco_centavos
FROM pratos_ordenados
WHERE rn = 1;

WITH cliente_vencedor AS (
    SELECT
        codigo, cliente_nome, COALESCE(telefone, '') AS tel_chave,
        ROW_NUMBER() OVER (
            PARTITION BY codigo
            ORDER BY (telefone IS NOT NULL) DESC, criado_em DESC, id DESC
        ) AS rn
    FROM _linhas_normalizadas
),
agregado_pedidos AS (
    SELECT
        codigo,
        CASE MAX(
            CASE status
                WHEN 'cancelado' THEN 4
                WHEN 'entregue' THEN 3
                WHEN 'em_preparo' THEN 2
                WHEN 'aberto' THEN 1
                ELSE 0
            END
        )
            WHEN 4 THEN 'cancelado'
            WHEN 3 THEN 'entregue'
            WHEN 2 THEN 'em_preparo'
            WHEN 1 THEN 'aberto'
        END AS status,
        MIN(criado_em) AS criado_em,
        SUM(quantidade * preco_centavos) AS total_centavos
    FROM _linhas_normalizadas
    GROUP BY codigo
)
INSERT INTO pedidos (codigo, cliente_id, status, criado_em, total_centavos)
SELECT ap.codigo, c.id, ap.status, ap.criado_em, ap.total_centavos
FROM agregado_pedidos ap
JOIN cliente_vencedor cv ON cv.codigo = ap.codigo AND cv.rn = 1
JOIN clientes c ON c.nome = cv.cliente_nome AND COALESCE(c.telefone, '') = cv.tel_chave;

INSERT INTO itens_pedido (id, pedido_id, item_cardapio_id, quantidade, preco_unitario_centavos)
SELECT v.id, p.id, ic.id, v.quantidade, v.preco_centavos
FROM _linhas_normalizadas v
JOIN pedidos p ON p.codigo = v.codigo
JOIN itens_cardapio ic ON ic.nome = v.prato;

DROP TABLE _linhas_normalizadas;
DROP TABLE pedidos_v1;

COMMIT;
