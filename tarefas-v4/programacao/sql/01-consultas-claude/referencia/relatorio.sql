-- Relatório final: classificação + aproveitamento em campo + artilheiro do time + forma recente.
WITH campo AS (
    SELECT time_id, SUM(pontos) AS pontos_campo FROM v_jogos GROUP BY time_id
),
artilheiros AS (
    SELECT va.time_id, j.nome, va.gols,
           ROW_NUMBER() OVER (PARTITION BY va.time_id ORDER BY va.gols DESC, j.nome) AS ordem
    FROM v_artilharia va JOIN jogadores j ON j.id = va.jogador_id
),
recentes AS (
    SELECT time_id, rodada,
           CASE pontos WHEN 3 THEN 'V' WHEN 1 THEN 'E' ELSE 'D' END AS letra,
           ROW_NUMBER() OVER (PARTITION BY time_id ORDER BY rodada DESC) AS recencia
    FROM v_jogos
),
forma AS (
    SELECT time_id, group_concat(letra, '' ORDER BY rodada) AS forma
    FROM recentes WHERE recencia <= 3
    GROUP BY time_id
)
SELECT c.posicao,
       t.nome AS time,
       c.pontos,
       c.jogos,
       CASE WHEN c.jogos > 0 THEN (200 * cp.pontos_campo + 3 * c.jogos) / (6 * c.jogos) END AS aproveitamento,
       a.nome AS artilheiro,
       a.gols AS gols_artilheiro,
       f.forma
FROM v_classificacao c
JOIN times t ON t.id = c.time_id
LEFT JOIN campo cp ON cp.time_id = c.time_id
LEFT JOIN artilheiros a ON a.time_id = c.time_id AND a.ordem = 1
LEFT JOIN forma f ON f.time_id = c.time_id
ORDER BY c.posicao, t.nome
