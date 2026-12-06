-- Pontos por partida realizada e soma acumulada por time (window SUM).
WITH pontos AS (
    SELECT mandante_id AS time_id, rodada,
           CASE WHEN gols_mandante > gols_visitante THEN 3 WHEN gols_mandante = gols_visitante THEN 1 ELSE 0 END AS pontos
    FROM partidas WHERE gols_mandante IS NOT NULL
    UNION ALL
    SELECT visitante_id, rodada,
           CASE WHEN gols_visitante > gols_mandante THEN 3 WHEN gols_visitante = gols_mandante THEN 1 ELSE 0 END
    FROM partidas WHERE gols_mandante IS NOT NULL
)
SELECT t.nome AS time, p.rodada, p.pontos,
       SUM(p.pontos) OVER (PARTITION BY p.time_id ORDER BY p.rodada
                           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS acumulado
FROM pontos p
JOIN times t ON t.id = p.time_id
ORDER BY time, p.rodada;
