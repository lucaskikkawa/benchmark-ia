-- Relatório por linha entre :inicio e :fim ('AAAA-MM-DD', os dois dias inclusive), sobre
-- v_receita_diaria. Só linhas com movimento no período; ordem: receita desc, código.
WITH periodo AS (
    SELECT * FROM v_receita_diaria WHERE dia BETWEEN :inicio AND :fim
),
por_linha AS (
    SELECT codigo,
           linha,
           SUM(viagens) AS viagens,
           SUM(receita_centavos) AS receita_centavos,
           COUNT(*) AS dias
    FROM periodo
    GROUP BY codigo
),
pico AS (
    -- dia de mais viagens de cada linha; empate -> o dia mais antigo
    SELECT codigo, dia AS dia_pico
    FROM (SELECT codigo, dia,
                 ROW_NUMBER() OVER (PARTITION BY codigo ORDER BY viagens DESC, dia) AS ordem
          FROM periodo)
    WHERE ordem = 1
)
SELECT p.codigo,
       p.linha,
       p.viagens,
       'R$ ' || replace(printf('%,d', p.receita_centavos / 100), ',', '.')
             || ',' || printf('%02d', p.receita_centavos % 100) AS receita,
       p.dias,
       -- média por dia com movimento, em centavos, arredondada meio para cima
       (2 * p.receita_centavos + p.dias) / (2 * p.dias) AS media_diaria_centavos,
       k.dia_pico
FROM por_linha p
JOIN pico k ON k.codigo = p.codigo
ORDER BY p.receita_centavos DESC, p.codigo;
