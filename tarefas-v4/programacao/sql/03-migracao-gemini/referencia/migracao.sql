BEGIN TRANSACTION;

CREATE TABLE clientes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    telefone TEXT
);

CREATE UNIQUE INDEX idx_clientes_nome_telefone
    ON clientes (nome, COALESCE(telefone, ''));

CREATE TABLE itens_cardapio (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL UNIQUE,
    categoria TEXT NOT NULL,
    preco_atual_centavos INTEGER NOT NULL CHECK (preco_atual_centavos >= 0)
);

CREATE TABLE pedidos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo TEXT NOT NULL UNIQUE,
    cliente_id INTEGER NOT NULL REFERENCES clientes(id),
    status TEXT NOT NULL CHECK (status IN ('aberto', 'em_preparo', 'entregue', 'cancelado')),
    criado_em TEXT NOT NULL,
    total_centavos INTEGER NOT NULL CHECK (total_centavos >= 0)
);

CREATE TABLE itens_pedido (
    id INTEGER PRIMARY KEY,
    pedido_id INTEGER NOT NULL REFERENCES pedidos(id) ON DELETE CASCADE,
    item_cardapio_id INTEGER NOT NULL REFERENCES itens_cardapio(id),
    quantidade INTEGER NOT NULL CHECK (quantidade > 0),
    preco_unitario_centavos INTEGER NOT NULL CHECK (preco_unitario_centavos >= 0)
);

CREATE TEMP VIEW linhas_normalizadas AS
WITH precos AS (
    SELECT *, TRIM(REPLACE(REPLACE(TRIM(preco_unitario_texto), 'R$', ''), ',', '.')) AS preco
    FROM pedidos_v1
), partes AS (
    SELECT *, INSTR(preco, '.') AS separador
    FROM precos
)
SELECT
    id,
    TRIM(codigo_pedido) AS codigo,
    TRIM(cliente_nome) AS cliente_nome,
    NULLIF(TRIM(cliente_telefone), '') AS telefone,
    TRIM(prato_nome) AS prato,
    TRIM(categoria) AS categoria,
    CASE TRIM(status)
        WHEN 'novo' THEN 'aberto'
        WHEN 'preparando' THEN 'em_preparo'
        WHEN 'finalizado' THEN 'entregue'
        ELSE TRIM(status)
    END AS status,
    criado_em,
    quantidade,
    CAST(CASE WHEN separador = 0 THEN preco ELSE SUBSTR(preco, 1, separador - 1) END AS INTEGER) * 100
    + CASE WHEN separador = 0 THEN 0
           ELSE CAST(SUBSTR(SUBSTR(preco, separador + 1) || '00', 1, 2) AS INTEGER)
      END AS preco_centavos
FROM partes;

INSERT INTO clientes (nome, telefone)
SELECT DISTINCT cliente_nome, telefone
FROM linhas_normalizadas;

WITH pratos_normalizados AS (
    SELECT
        prato,
        categoria,
        preco_centavos,
        ROW_NUMBER() OVER (PARTITION BY prato ORDER BY id DESC) AS rn
    FROM linhas_normalizadas
)
INSERT INTO itens_cardapio (nome, categoria, preco_atual_centavos)
SELECT prato, categoria, preco_centavos
FROM pratos_normalizados
WHERE rn = 1;

WITH agregado_pedidos AS (
    SELECT
        codigo,
        MIN(cliente_nome) AS cliente_nome,
        MIN(COALESCE(telefone, '')) AS tel_chave,
        MIN(status) AS status,
        MIN(criado_em) AS criado_em,
        SUM(quantidade * preco_centavos) AS total_centavos
    FROM linhas_normalizadas
    GROUP BY codigo
)
INSERT INTO pedidos (codigo, cliente_id, status, criado_em, total_centavos)
SELECT
    ap.codigo,
    c.id,
    ap.status,
    ap.criado_em,
    ap.total_centavos
FROM agregado_pedidos ap
JOIN clientes c
  ON c.nome = ap.cliente_nome
 AND COALESCE(c.telefone, '') = ap.tel_chave;

INSERT INTO itens_pedido (id, pedido_id, item_cardapio_id, quantidade, preco_unitario_centavos)
SELECT
    v.id,
    p.id,
    ic.id,
    v.quantidade,
    v.preco_centavos
FROM linhas_normalizadas v
JOIN pedidos p ON p.codigo = v.codigo
JOIN itens_cardapio ic ON ic.nome = v.prato;

DROP VIEW linhas_normalizadas;
DROP TABLE pedidos_v1;

CREATE VIEW vw_resumo_pedidos AS
SELECT
    p.codigo AS codigo_pedido,
    c.nome AS cliente_nome,
    p.status,
    p.criado_em,
    COALESCE(SUM(ip.quantidade), 0) AS qtd_itens,
    p.total_centavos
FROM pedidos p
JOIN clientes c ON c.id = p.cliente_id
LEFT JOIN itens_pedido ip ON ip.pedido_id = p.id
GROUP BY p.id, p.codigo, c.nome, p.status, p.criado_em, p.total_centavos;

COMMIT;
