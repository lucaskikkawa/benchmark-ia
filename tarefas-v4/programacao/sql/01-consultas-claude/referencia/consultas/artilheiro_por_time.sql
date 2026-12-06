-- Maior artilheiro de cada time (desempate pelo nome) via ROW_NUMBER.
WITH por_jogador AS (
    SELECT j.time_id, j.nome AS jogador, COUNT(*) AS gols
    FROM gols g
    JOIN jogadores j ON j.id = g.jogador_id
    WHERE g.contra = 0
    GROUP BY j.id
),
ordenado AS (
    SELECT time_id, jogador, gols,
           ROW_NUMBER() OVER (PARTITION BY time_id ORDER BY gols DESC, jogador) AS posicao
    FROM por_jogador
)
SELECT t.nome AS time, o.jogador, o.gols
FROM ordenado o
JOIN times t ON t.id = o.time_id
WHERE o.posicao = 1
ORDER BY time;
