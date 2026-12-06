BEGIN;

CREATE TABLE clientes (
    id INTEGER PRIMARY KEY,
    email TEXT NOT NULL UNIQUE
);

INSERT INTO clientes (email)
SELECT DISTINCT lower(trim(email))
FROM pedidos;

CREATE TABLE pedidos_novos (
    id INTEGER PRIMARY KEY,
    cliente_id INTEGER NOT NULL REFERENCES clientes(id),
    total_centavos INTEGER NOT NULL
);

INSERT INTO pedidos_novos (id, cliente_id, total_centavos)
SELECT p.id, c.id, p.total_centavos
FROM pedidos AS p
JOIN clientes AS c ON c.email = lower(trim(p.email));

DROP TABLE pedidos;
ALTER TABLE pedidos_novos RENAME TO pedidos;

COMMIT;
