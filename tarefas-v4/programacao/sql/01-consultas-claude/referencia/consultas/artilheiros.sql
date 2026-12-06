-- Artilharia: gols válidos (sem gols contra) por jogador.
SELECT j.nome AS jogador,
       t.nome AS time,
       COUNT(*) AS gols
FROM gols g
JOIN jogadores j ON j.id = g.jogador_id
JOIN times t ON t.id = j.time_id
WHERE g.contra = 0
GROUP BY j.id
ORDER BY gols DESC, jogador, time;
