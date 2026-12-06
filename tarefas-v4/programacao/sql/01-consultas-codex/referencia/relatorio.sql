WITH receitas_por_pedido AS (
    SELECT
        p.id,
        p.cliente_id,
        substr(p.criado_em, 1, 7) AS mes,
        coalesce(sum(i.quantidade * i.preco_centavos), 0) AS receita
    FROM pedidos AS p
    LEFT JOIN itens_pedido AS i ON i.pedido_id = p.id
    WHERE p.status = 'pago'
    GROUP BY p.id
),
totais AS (
    SELECT mes, cliente_id, count(*) AS pedidos_pagos, sum(receita) AS total_centavos
    FROM receitas_por_pedido
    GROUP BY mes, cliente_id
)
SELECT
    t.mes, t.cliente_id, c.nome, t.pedidos_pagos, t.total_centavos,
    dense_rank() OVER (PARTITION BY t.mes ORDER BY t.total_centavos DESC) AS posicao
FROM totais AS t
JOIN clientes AS c ON c.id = t.cliente_id
ORDER BY t.mes, posicao, t.cliente_id;
