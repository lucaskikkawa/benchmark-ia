CREATE VIEW classificacao_mensal AS
WITH agrupados AS (
    SELECT
        mes,
        cliente_id,
        COUNT(*) AS pedidos_pagos,
        SUM(liquido) AS total_centavos,
        SUM(CASE WHEN liquido = 0 THEN 1 ELSE 0 END) AS pedidos_zerados
    FROM receitas_pedido
    GROUP BY
        mes,
        cliente_id
),
numerados AS (
    SELECT
        mes,
        cliente_id,
        pedidos_pagos,
        total_centavos,
        pedidos_zerados,
        DENSE_RANK() OVER (
            PARTITION BY mes
            ORDER BY total_centavos DESC
        ) AS posicao,
        CAST(SUBSTR(mes, 1, 4) AS INTEGER) * 12 + CAST(SUBSTR(mes, 6, 2) AS INTEGER) AS numero_mes
    FROM agrupados
),
anterior AS (
    SELECT
        mes,
        cliente_id,
        pedidos_pagos,
        total_centavos,
        pedidos_zerados,
        posicao,
        numero_mes,
        LAG(numero_mes) OVER janela AS numero_anterior,
        LAG(total_centavos) OVER janela AS receita_anterior,
        LAG(posicao) OVER janela AS ranking_anterior
    FROM numerados
    WINDOW janela AS (
        PARTITION BY cliente_id
        ORDER BY mes
    )
)
SELECT
    mes,
    cliente_id,
    pedidos_pagos,
    total_centavos,
    pedidos_zerados,
    posicao,
    CASE WHEN numero_anterior = numero_mes - 1 THEN receita_anterior END AS total_anterior,
    CASE WHEN numero_anterior = numero_mes - 1 THEN ranking_anterior END AS posicao_anterior
FROM anterior;
