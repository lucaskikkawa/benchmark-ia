CREATE TABLE pedidos_v1 (
    id INTEGER PRIMARY KEY,
    codigo_pedido TEXT NOT NULL,
    cliente_nome TEXT NOT NULL,
    cliente_telefone TEXT,
    prato_nome TEXT NOT NULL,
    categoria TEXT NOT NULL,
    preco_unitario_texto TEXT NOT NULL,
    quantidade INTEGER NOT NULL,
    status TEXT NOT NULL,
    criado_em TEXT NOT NULL
);
