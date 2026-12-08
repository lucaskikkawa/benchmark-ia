CREATE TABLE clientes (
    id INTEGER PRIMARY KEY,
    email TEXT NOT NULL UNIQUE
);

INSERT INTO clientes (
    id,
    email
)
SELECT
    MIN(id),
    canonico
FROM temp.emails_migracao
GROUP BY canonico;

CREATE TABLE pedidos_novos (
    id INTEGER PRIMARY KEY,
    cliente_id INTEGER NOT NULL REFERENCES clientes(id),
    total_centavos INTEGER NOT NULL
);

INSERT INTO pedidos_novos (
    id,
    cliente_id,
    total_centavos
)
SELECT
    origem.id,
    cliente.id,
    origem.total_centavos
FROM temp.emails_migracao AS origem
JOIN clientes AS cliente ON cliente.email = origem.canonico;

DROP TABLE pedidos;

ALTER TABLE pedidos_novos RENAME TO pedidos;

CREATE INDEX idx_pedidos_cliente
ON pedidos (cliente_id);
