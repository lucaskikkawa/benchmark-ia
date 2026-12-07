CREATE VIEW IF NOT EXISTS vw_resumo_pedidos AS
SELECT
    p.codigo AS codigo_pedido,
    c.nome AS cliente_nome,
    c.telefone AS cliente_telefone,
    p.status,
    p.criado_em,
    COALESCE(SUM(ip.quantidade), 0) AS qtd_itens,
    COUNT(ip.id) AS qtd_linhas,
    p.total_centavos,
    CASE
        WHEN COALESCE(SUM(ip.quantidade), 0) = 0 THEN 0
        ELSE (p.total_centavos / SUM(ip.quantidade))
           + CASE WHEN (p.total_centavos % SUM(ip.quantidade)) * 2 >= SUM(ip.quantidade) THEN 1 ELSE 0 END
    END AS preco_medio_item_centavos
FROM pedidos p
JOIN clientes c ON c.id = p.cliente_id
LEFT JOIN itens_pedido ip ON ip.pedido_id = p.id
GROUP BY p.id, p.codigo, c.nome, c.telefone, p.status, p.criado_em, p.total_centavos;

CREATE VIEW IF NOT EXISTS vw_relatorio_clientes AS
WITH resumo_cli AS (
    SELECT
        c.id AS cliente_id,
        c.nome AS cliente_nome,
        c.telefone AS cliente_telefone,
        COUNT(p.id) AS qtd_pedidos,
        COALESCE(SUM(CASE WHEN p.status = 'cancelado' THEN 1 ELSE 0 END), 0) AS qtd_pedidos_cancelados,
        COALESCE(SUM(CASE WHEN p.status <> 'cancelado' THEN 1 ELSE 0 END), 0) AS qtd_validos,
        COALESCE(SUM(CASE WHEN p.status <> 'cancelado' THEN p.total_centavos ELSE 0 END), 0) AS total_gasto_centavos
    FROM clientes c
    LEFT JOIN pedidos p ON p.cliente_id = c.id
    GROUP BY c.id, c.nome, c.telefone
)
SELECT
    cliente_id,
    cliente_nome,
    cliente_telefone,
    qtd_pedidos,
    qtd_pedidos_cancelados,
    total_gasto_centavos,
    CASE
        WHEN qtd_validos = 0 THEN 0
        ELSE (total_gasto_centavos / qtd_validos)
           + CASE WHEN (total_gasto_centavos % qtd_validos) * 2 >= qtd_validos THEN 1 ELSE 0 END
    END AS ticket_medio_centavos
FROM resumo_cli;
