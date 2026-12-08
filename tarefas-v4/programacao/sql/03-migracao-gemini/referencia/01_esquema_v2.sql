CREATE TABLE IF NOT EXISTS clientes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL CHECK (LENGTH(TRIM(nome)) > 0),
    telefone TEXT CHECK (
        telefone IS NULL
        OR (LENGTH(telefone) BETWEEN 8 AND 13 AND telefone NOT GLOB '*[^0-9]*')
    )
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_clientes_nome_telefone
    ON clientes (nome, COALESCE(telefone, ''));

CREATE TABLE IF NOT EXISTS itens_cardapio (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL UNIQUE CHECK (LENGTH(TRIM(nome)) > 0),
    categoria TEXT NOT NULL CHECK (LENGTH(TRIM(categoria)) > 0),
    preco_atual_centavos INTEGER NOT NULL CHECK (preco_atual_centavos >= 0)
);

CREATE TABLE IF NOT EXISTS pedidos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo TEXT NOT NULL UNIQUE CHECK (LENGTH(TRIM(codigo)) > 0),
    cliente_id INTEGER NOT NULL REFERENCES clientes(id) ON DELETE RESTRICT,
    status TEXT NOT NULL CHECK (status IN ('aberto', 'em_preparo', 'entregue', 'cancelado')),
    criado_em TEXT NOT NULL CHECK (
        LENGTH(criado_em) = 19
        AND criado_em GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9] [0-9][0-9]:[0-9][0-9]:[0-9][0-9]'
        AND SUBSTR(criado_em, 12, 2) <= '23'
        AND datetime(criado_em) IS criado_em
    ),
    total_centavos INTEGER NOT NULL CHECK (total_centavos >= 0)
);

CREATE INDEX IF NOT EXISTS idx_pedidos_cliente_id
    ON pedidos (cliente_id);

CREATE TABLE IF NOT EXISTS itens_pedido (
    id INTEGER PRIMARY KEY,
    pedido_id INTEGER NOT NULL REFERENCES pedidos(id) ON DELETE CASCADE,
    item_cardapio_id INTEGER NOT NULL REFERENCES itens_cardapio(id) ON DELETE RESTRICT,
    quantidade INTEGER NOT NULL CHECK (quantidade > 0),
    preco_unitario_centavos INTEGER NOT NULL CHECK (preco_unitario_centavos >= 0)
);

CREATE INDEX IF NOT EXISTS idx_itens_pedido_pedido_id
    ON itens_pedido (pedido_id);

CREATE INDEX IF NOT EXISTS idx_itens_pedido_cardapio_id
    ON itens_pedido (item_cardapio_id);
