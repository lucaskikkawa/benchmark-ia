-- Uma linha por (time, partida realizada) com gols pró e contra; LEFT JOIN mantém times sem jogos.
WITH resultados AS (
    SELECT mandante_id AS time_id, gols_mandante AS pro, gols_visitante AS contra
    FROM partidas WHERE gols_mandante IS NOT NULL
    UNION ALL
    SELECT visitante_id, gols_visitante, gols_mandante
    FROM partidas WHERE gols_mandante IS NOT NULL
)
SELECT t.nome AS time,
       COALESCE(SUM(CASE WHEN r.pro > r.contra THEN 3 WHEN r.pro = r.contra THEN 1 ELSE 0 END), 0) AS pontos,
       COUNT(r.time_id) AS jogos,
       COALESCE(SUM(r.pro > r.contra), 0) AS vitorias,
       COALESCE(SUM(r.pro - r.contra), 0) AS saldo
FROM times t
LEFT JOIN resultados r ON r.time_id = t.id
GROUP BY t.id
ORDER BY pontos DESC, vitorias DESC, saldo DESC, time;
