-- Camada de views: jogos por time -> artilharia -> classificação (com punições).
CREATE VIEW v_jogos AS
WITH lados AS (
    SELECT mandante_id AS time_id, id AS partida_id, rodada,
           gols_mandante AS gols_pro, gols_visitante AS gols_contra
    FROM partidas WHERE gols_mandante IS NOT NULL
    UNION ALL
    SELECT visitante_id, id, rodada, gols_visitante, gols_mandante
    FROM partidas WHERE gols_mandante IS NOT NULL
)
SELECT time_id, partida_id, rodada, gols_pro, gols_contra,
       CASE WHEN gols_pro > gols_contra THEN 3 WHEN gols_pro = gols_contra THEN 1 ELSE 0 END AS pontos
FROM lados;

CREATE VIEW v_artilharia AS
SELECT g.jogador_id, j.time_id, COUNT(*) AS gols
FROM gols g
JOIN jogadores j ON j.id = g.jogador_id
JOIN partidas p ON p.id = g.partida_id
WHERE g.contra = 0 AND p.wo IS NULL
GROUP BY g.jogador_id, j.time_id;

CREATE VIEW v_classificacao AS
WITH somas AS (
    SELECT t.id AS time_id,
           COALESCE(SUM(vj.pontos), 0)
             - (SELECT COALESCE(SUM(pu.pontos), 0) FROM punicoes pu WHERE pu.time_id = t.id) AS pontos,
           COUNT(vj.partida_id) AS jogos,
           COALESCE(SUM(vj.gols_pro > vj.gols_contra), 0) AS vitorias,
           COALESCE(SUM(vj.gols_pro - vj.gols_contra), 0) AS saldo,
           COALESCE(SUM(vj.gols_pro), 0) AS gols_pro
    FROM times t
    LEFT JOIN v_jogos vj ON vj.time_id = t.id
    GROUP BY t.id
)
SELECT RANK() OVER (ORDER BY pontos DESC, vitorias DESC, saldo DESC, gols_pro DESC) AS posicao,
       time_id, pontos, jogos, vitorias, saldo, gols_pro
FROM somas;
