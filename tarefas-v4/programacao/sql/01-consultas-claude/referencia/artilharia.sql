-- Ranking de artilheiros sobre v_artilharia: posição no estilo competição (empates dividem a
-- posição), nome do jogador e do time e a participação do jogador nos gols válidos do time.
WITH do_time AS (
    SELECT time_id, SUM(gols) AS gols_time FROM v_artilharia GROUP BY time_id
)
SELECT RANK() OVER (ORDER BY va.gols DESC) AS posicao,
       j.nome AS jogador,
       t.nome AS time,
       va.gols,
       -- gols * 100 / gols do time, inteiro arredondado meio para cima
       (200 * va.gols + dt.gols_time) / (2 * dt.gols_time) AS participacao
FROM v_artilharia va
JOIN jogadores j ON j.id = va.jogador_id
JOIN times t ON t.id = va.time_id
JOIN do_time dt ON dt.time_id = va.time_id
ORDER BY posicao, jogador, time
