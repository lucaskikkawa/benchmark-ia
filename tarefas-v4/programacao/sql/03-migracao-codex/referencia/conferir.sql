CREATE TABLE auditoria_migracao (
    cliente_id INTEGER PRIMARY KEY,
    dominio TEXT NOT NULL,
    pedidos INTEGER NOT NULL,
    variantes INTEGER NOT NULL,
    aliases_removidos INTEGER NOT NULL,
    pedidos_negativos INTEGER NOT NULL,
    menor_total INTEGER NOT NULL,
    maior_total INTEGER NOT NULL
);

-- Uma divergência aborta a etapa e permite reverter toda a transação.
CREATE TEMP TABLE validacao_migracao (
    falhas INTEGER NOT NULL CHECK (falhas = 0)
);

WITH origem_divergente AS (
    SELECT COUNT(*) AS falhas
    FROM temp.entrada_migracao AS origem
    LEFT JOIN temp.emails_migracao AS preparado ON preparado.id = origem.id
    WHERE preparado.id IS NULL OR preparado.total_centavos IS NOT origem.total_centavos
       OR preparado.normalizado IS NOT LOWER(TRIM(origem.email, CHAR(32,9,13,10)))
),
extras_preparados AS (
    SELECT COUNT(*) AS falhas
    FROM temp.emails_migracao AS preparado
    LEFT JOIN temp.entrada_migracao AS origem ON origem.id = preparado.id
    WHERE origem.id IS NULL
),
dominios_divergentes AS (
    SELECT COUNT(*) AS falhas
    FROM temp.emails_migracao
    WHERE dominio <> SUBSTR(canonico, INSTR(canonico, '@') + 1)
       OR dominio <> SUBSTR(normalizado, INSTR(normalizado, '@') + 1)
),
ausentes_ou_alterados AS (
    SELECT COUNT(*) AS falhas
    FROM temp.emails_migracao AS origem
    LEFT JOIN pedidos AS pedido ON pedido.id = origem.id
    LEFT JOIN clientes AS cliente ON cliente.id = pedido.cliente_id
    WHERE pedido.id IS NULL
       OR pedido.total_centavos <> origem.total_centavos
       OR cliente.id IS NULL
       OR cliente.email <> origem.canonico
),
pedidos_extras AS (
    SELECT COUNT(*) AS falhas
    FROM pedidos AS pedido
    LEFT JOIN temp.emails_migracao AS origem ON origem.id = pedido.id
    WHERE origem.id IS NULL
),
ids_esperados AS (
    SELECT canonico, MIN(id) AS id
    FROM temp.emails_migracao
    GROUP BY canonico
),
clientes_divergentes AS (
    SELECT COUNT(*) AS falhas
    FROM clientes AS cliente
    LEFT JOIN ids_esperados AS esperado ON esperado.canonico = cliente.email
    WHERE esperado.id IS NULL OR esperado.id <> cliente.id
)
INSERT INTO temp.validacao_migracao (falhas)
SELECT falhas FROM ausentes_ou_alterados
UNION ALL
SELECT falhas FROM pedidos_extras
UNION ALL
SELECT falhas FROM clientes_divergentes
UNION ALL
SELECT falhas FROM dominios_divergentes
UNION ALL
SELECT falhas FROM origem_divergente
UNION ALL
SELECT falhas FROM extras_preparados;

INSERT INTO auditoria_migracao (
    cliente_id,
    dominio,
    pedidos,
    variantes,
    aliases_removidos,
    pedidos_negativos,
    menor_total,
    maior_total
)
SELECT
    cliente.id,
    origem.dominio,
    COUNT(*),
    COUNT(DISTINCT origem.normalizado),
    SUM(CASE WHEN origem.normalizado <> origem.canonico THEN 1 ELSE 0 END),
    SUM(CASE WHEN origem.total_centavos < 0 THEN 1 ELSE 0 END),
    MIN(origem.total_centavos),
    MAX(origem.total_centavos)
FROM temp.emails_migracao AS origem
JOIN clientes AS cliente ON cliente.email = origem.canonico
GROUP BY
    cliente.id,
    origem.dominio;


CREATE TABLE auditoria_variantes (
    cliente_id INTEGER NOT NULL,
    primeiro_pedido INTEGER NOT NULL,
    alias INTEGER NOT NULL,
    pedidos INTEGER NOT NULL,
    pedidos_negativos INTEGER NOT NULL,
    menor_total INTEGER NOT NULL,
    maior_total INTEGER NOT NULL,
    PRIMARY KEY (cliente_id, primeiro_pedido)
);

INSERT INTO auditoria_variantes (
    cliente_id, primeiro_pedido, alias, pedidos, pedidos_negativos, menor_total, maior_total
)
SELECT
    cliente.id,
    MIN(origem.id),
    CASE WHEN origem.normalizado <> origem.canonico THEN 1 ELSE 0 END,
    COUNT(*),
    SUM(CASE WHEN origem.total_centavos < 0 THEN 1 ELSE 0 END),
    MIN(origem.total_centavos),
    MAX(origem.total_centavos)
FROM temp.emails_migracao AS origem
JOIN clientes AS cliente ON cliente.email = origem.canonico
GROUP BY cliente.id, origem.normalizado, origem.canonico;

CREATE VIEW auditoria_repeticoes AS
SELECT
    cliente.cliente_id,
    cliente.dominio,
    SUM(CASE WHEN variante.pedidos > 1 THEN 1 ELSE 0 END) AS variantes_repetidas,
    SUM(CASE WHEN variante.pedidos > 1 THEN variante.pedidos ELSE 0 END) AS pedidos_em_variantes_repetidas,
    SUM(CASE WHEN variante.alias = 1 THEN variante.pedidos ELSE 0 END) AS pedidos_com_alias
FROM auditoria_migracao AS cliente
JOIN auditoria_variantes AS variante ON variante.cliente_id = cliente.cliente_id
GROUP BY cliente.cliente_id, cliente.dominio;


CREATE TABLE auditoria_pedidos (
    pedido_id INTEGER PRIMARY KEY,
    cliente_id INTEGER NOT NULL,
    primeiro_pedido INTEGER NOT NULL,
    total_centavos INTEGER NOT NULL
);

WITH chaves_variantes AS (
    SELECT
        id,
        canonico,
        total_centavos,
        MIN(id) OVER (PARTITION BY canonico, normalizado) AS primeiro_pedido
    FROM temp.emails_migracao
)
INSERT INTO auditoria_pedidos (pedido_id, cliente_id, primeiro_pedido, total_centavos)
SELECT v.id, c.id, v.primeiro_pedido, v.total_centavos
FROM chaves_variantes AS v
JOIN clientes AS c ON c.email = v.canonico;

DROP TABLE temp.entrada_migracao;
DROP TABLE temp.validacao_migracao;
DROP TABLE temp.emails_migracao;
