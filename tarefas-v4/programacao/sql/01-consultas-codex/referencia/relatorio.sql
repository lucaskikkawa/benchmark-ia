SELECT
    classificacao_mensal.mes,
    classificacao_mensal.cliente_id,
    clientes.nome,
    classificacao_mensal.pedidos_pagos,
    classificacao_mensal.total_centavos,
    classificacao_mensal.posicao
FROM classificacao_mensal
JOIN clientes ON clientes.id = classificacao_mensal.cliente_id
ORDER BY
    classificacao_mensal.mes,
    classificacao_mensal.posicao,
    classificacao_mensal.cliente_id;
