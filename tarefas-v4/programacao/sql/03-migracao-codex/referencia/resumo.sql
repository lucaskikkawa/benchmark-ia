WITH por_dominio AS (
    SELECT
        dominio,
        COUNT(*) AS clientes,
        SUM(pedidos) AS pedidos,
        SUM(variantes) AS variantes,
        SUM(aliases_removidos) AS aliases_removidos,
        SUM(pedidos_negativos) AS pedidos_negativos,
        MIN(menor_total) AS menor_total,
        MAX(maior_total) AS maior_total,
        SUM(CASE WHEN variantes > 1 THEN 1 ELSE 0 END) AS clientes_consolidados,
        MAX(pedidos) AS maior_volume
    FROM auditoria_migracao
    GROUP BY dominio
),
com_maior_cliente AS (
    SELECT
        resumo.dominio,
        resumo.clientes,
        resumo.pedidos,
        resumo.variantes,
        resumo.aliases_removidos,
        resumo.pedidos_negativos,
        resumo.menor_total,
        resumo.maior_total,
        resumo.clientes_consolidados,
        resumo.maior_volume,
        MIN(auditoria.cliente_id) AS cliente_maior_volume
    FROM por_dominio AS resumo
    JOIN auditoria_migracao AS auditoria
      ON auditoria.dominio = resumo.dominio
     AND auditoria.pedidos = resumo.maior_volume
    GROUP BY resumo.dominio
),
total AS (
    SELECT
        COALESCE(SUM(clientes), 0) AS clientes,
        COALESCE(SUM(pedidos), 0) AS pedidos,
        COALESCE(SUM(variantes), 0) AS variantes,
        COALESCE(SUM(aliases_removidos), 0) AS aliases_removidos,
        COALESCE(SUM(pedidos_negativos), 0) AS pedidos_negativos,
        MIN(menor_total) AS menor_total,
        MAX(maior_total) AS maior_total,
        COALESCE(SUM(clientes_consolidados), 0) AS clientes_consolidados,
        MAX(maior_volume) AS maior_volume
    FROM com_maior_cliente
),
linhas AS (
    SELECT
        NULL AS dominio,
        clientes,
        pedidos,
        variantes,
        aliases_removidos,
        pedidos_negativos,
        menor_total,
        maior_total,
        clientes_consolidados,
        maior_volume,
        (
            SELECT MIN(cliente_maior_volume)
            FROM com_maior_cliente
            WHERE com_maior_cliente.maior_volume = total.maior_volume
        ) AS cliente_maior_volume,
        0 AS ordem
    FROM total

    UNION ALL

    SELECT
        dominio,
        clientes,
        pedidos,
        variantes,
        aliases_removidos,
        pedidos_negativos,
        menor_total,
        maior_total,
        clientes_consolidados,
        maior_volume,
        cliente_maior_volume,
        1
    FROM com_maior_cliente
)
SELECT
    dominio, clientes, pedidos, variantes, aliases_removidos, pedidos_negativos,
    menor_total, maior_total, clientes_consolidados, maior_volume, cliente_maior_volume
FROM linhas
ORDER BY ordem, dominio COLLATE BINARY;
