CREATE VIEW receitas_pedido AS
WITH itens AS (
    SELECT
        pedido_id,
        SUM(quantidade * preco_centavos) AS bruto
    FROM itens_pedido
    GROUP BY pedido_id
),
ajustes AS (
    SELECT
        pedido_id,
        SUM(CASE WHEN tipo = 'desconto' THEN centavos ELSE 0 END) AS desconto,
        SUM(CASE WHEN tipo = 'frete' THEN centavos ELSE 0 END) AS frete,
        SUM(CASE WHEN tipo = 'estorno' THEN centavos ELSE 0 END) AS estorno
    FROM ajustes_pedido
    GROUP BY pedido_id
),
pagos AS (
    SELECT
        pedidos.id AS pedido_id,
        pedidos.cliente_id,
        SUBSTR(pedidos.criado_em, 1, 7) AS mes,
        COALESCE(itens.bruto, 0) AS bruto,
        COALESCE(ajustes.desconto, 0) AS desconto,
        COALESCE(ajustes.frete, 0) AS frete,
        COALESCE(ajustes.estorno, 0) AS estorno
    FROM pedidos
    LEFT JOIN itens ON itens.pedido_id = pedidos.id
    LEFT JOIN ajustes ON ajustes.pedido_id = pedidos.id
    WHERE pedidos.status = 'pago'
),
mercadoria AS (
    SELECT
        pedido_id,
        cliente_id,
        mes,
        bruto,
        MIN(bruto, desconto) AS desconto_aplicado,
        MAX(0, bruto - desconto) AS apos_desconto,
        frete,
        estorno
    FROM pagos
),
transporte AS (
    SELECT
        pedido_id,
        cliente_id,
        mes,
        bruto,
        desconto_aplicado,
        CASE WHEN apos_desconto > 0 THEN frete ELSE 0 END AS frete_aplicado,
        apos_desconto,
        estorno
    FROM mercadoria
),
cobranca AS (
    SELECT
        pedido_id,
        cliente_id,
        mes,
        bruto,
        desconto_aplicado,
        frete_aplicado,
        apos_desconto + frete_aplicado AS antes_estorno,
        estorno
    FROM transporte
)
SELECT
    pedido_id,
    cliente_id,
    mes,
    bruto,
    desconto_aplicado AS desconto,
    frete_aplicado AS frete,
    MIN(antes_estorno, estorno) AS estorno,
    MAX(0, antes_estorno - estorno) AS liquido
FROM cobranca;
