WITH cobrancas AS (
    SELECT
        mes,
        cliente_id,
        SUM(bruto) AS bruto,
        SUM(desconto) AS desconto,
        SUM(frete) AS frete,
        SUM(estorno) AS estorno,
        SUM(liquido) AS liquido
    FROM receitas_pedido
    GROUP BY
        mes,
        cliente_id
),
por_cliente AS (
    SELECT
        m.mes,
        m.cliente_id,
        m.pedidos_pagos,
        m.pedidos_zerados,
        c.bruto,
        c.desconto,
        c.frete,
        c.estorno,
        c.liquido,
        m.posicao,
        m.total_anterior,
        m.posicao_anterior,
        CASE
            WHEN m.total_anterior IS NULL THEN 'sem_historico'
            WHEN m.total_centavos > m.total_anterior THEN 'alta'
            WHEN m.total_centavos < m.total_anterior THEN 'queda'
            ELSE 'estavel'
        END AS tendencia,
        CASE
            WHEN m.total_anterior IS NOT NULL
            THEN m.total_centavos - m.total_anterior
        END AS variacao,
        CASE
            WHEN m.posicao_anterior IS NOT NULL
            THEN m.posicao_anterior - m.posicao
        END AS ganho_posicoes
    FROM classificacao_mensal m
    JOIN cobrancas c
      ON c.mes = m.mes
     AND c.cliente_id = m.cliente_id
),
por_mes AS (
    SELECT
        mes,
        COUNT(*) AS clientes,
        SUM(pedidos_pagos) AS pedidos_pagos,
        SUM(pedidos_zerados) AS pedidos_zerados,
        SUM(bruto) AS bruto,
        SUM(desconto) AS desconto,
        SUM(frete) AS frete,
        SUM(estorno) AS estorno,
        SUM(liquido) AS liquido,
        SUM(CASE WHEN tendencia = 'alta' THEN 1 ELSE 0 END) AS altas,
        SUM(CASE WHEN tendencia = 'queda' THEN 1 ELSE 0 END) AS quedas,
        SUM(CASE WHEN tendencia = 'estavel' THEN 1 ELSE 0 END) AS estaveis,
        SUM(CASE WHEN tendencia = 'sem_historico' THEN 1 ELSE 0 END) AS sem_historico
    FROM por_cliente
    GROUP BY mes
),
linhas AS (
    SELECT
        mes,
        'cliente' AS nivel,
        cliente_id,
        1 AS clientes,
        pedidos_pagos,
        pedidos_zerados,
        bruto,
        desconto,
        frete,
        estorno,
        liquido,
        posicao,
        total_anterior,
        posicao_anterior,
        variacao,
        ganho_posicoes,
        tendencia,
        CASE WHEN tendencia = 'alta' THEN 1 ELSE 0 END AS altas,
        CASE WHEN tendencia = 'queda' THEN 1 ELSE 0 END AS quedas,
        CASE WHEN tendencia = 'estavel' THEN 1 ELSE 0 END AS estaveis,
        CASE WHEN tendencia = 'sem_historico' THEN 1 ELSE 0 END AS sem_historico,
        1 AS ordem
    FROM por_cliente

    UNION ALL

    SELECT
        mes,
        'mes',
        NULL,
        clientes,
        pedidos_pagos,
        pedidos_zerados,
        bruto,
        desconto,
        frete,
        estorno,
        liquido,
        NULL,
        NULL,
        NULL,
        NULL,
        NULL,
        NULL,
        altas,
        quedas,
        estaveis,
        sem_historico,
        0
    FROM por_mes
)
SELECT
    mes, nivel, cliente_id, clientes, pedidos_pagos, pedidos_zerados,
    bruto, desconto, frete, estorno, liquido,
    posicao, total_anterior, posicao_anterior, variacao, ganho_posicoes, tendencia,
    altas, quedas, estaveis, sem_historico
FROM linhas
ORDER BY
    mes,
    ordem,
    posicao,
    cliente_id;
