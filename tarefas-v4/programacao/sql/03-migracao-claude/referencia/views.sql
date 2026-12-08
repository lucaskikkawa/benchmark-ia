-- Views sobre o esquema NOVO (rodam depois da migração).
-- v_viagens: uma linha por viagem, já com o tipo do cartão e a linha; dia e hora extraídos do momento.
CREATE VIEW v_viagens AS
SELECT v.id,
       v.cartao,
       c.tipo,
       l.codigo,
       l.nome AS linha,
       v.tarifa_centavos,
       v.momento,
       substr(v.momento, 1, 10) AS dia,
       CAST(substr(v.momento, 12, 2) AS INTEGER) AS hora
FROM viagens v
JOIN cartoes c ON c.numero = v.cartao
JOIN linhas l ON l.id = v.linha_id;

-- v_receita_diaria: movimento por dia e linha, encadeada em v_viagens.
CREATE VIEW v_receita_diaria AS
SELECT dia,
       codigo,
       linha,
       COUNT(*) AS viagens,
       COUNT(DISTINCT cartao) AS cartoes,
       SUM(tarifa_centavos) AS receita_centavos,
       SUM(CASE WHEN tarifa_centavos = 0 THEN 1 ELSE 0 END) AS gratuidades
FROM v_viagens
GROUP BY dia, codigo;
