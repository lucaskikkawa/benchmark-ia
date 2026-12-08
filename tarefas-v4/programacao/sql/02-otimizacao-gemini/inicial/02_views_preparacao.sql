-- Versão legada (lenta e não idempotente): usa strftime no WHERE, sem TRIM e com
-- múltiplas subconsultas correlacionadas em exames.

CREATE VIEW vw_atendimentos_elegiveis AS
SELECT
    a.id AS atendimento_id,
    u.id AS unidade_id,
    u.nome AS unidade_nome,
    m.nome AS medico_nome,
    a.paciente_id,
    a.data_atendimento,
    strftime('%Y-%m', a.data_atendimento) AS mes_ref,
    a.duracao_min,
    a.custo_centavos AS custo_atendimento
FROM atendimentos a
JOIN medicos m ON m.id = a.medico_id
JOIN unidades u ON u.id = a.unidade_id
WHERE a.status = 'concluido'
  AND m.especialidade = 'Cardiologia'
  AND u.cidade = 'São Paulo'
  AND strftime('%Y-%m', a.data_atendimento) IN ('2024-01', '2024-02')
  AND a.duracao_min >= 20
  AND a.duracao_min <= 180;

CREATE VIEW vw_metricas_atendimento AS
SELECT
    base.atendimento_id,
    base.unidade_id,
    base.unidade_nome,
    base.medico_nome,
    base.paciente_id,
    base.data_atendimento,
    base.mes_ref,
    base.custo_atendimento,
    base.qtd_exames,
    base.qtd_exames_urgentes,
    base.custo_exames,
    base.custo_exames_urgentes,
    base.desconto_exames,
    base.taxa_urgencia,
    base.custo_total,
    CASE
        WHEN base.custo_total = 0 THEN 0.0
        ELSE ROUND(100.0 * base.custo_exames / base.custo_total, 2)
    END AS pct_exames_custo,
    CASE
        WHEN base.qtd_exames_urgentes >= 2 OR base.custo_total >= 50000 THEN 'critico'
        WHEN base.qtd_exames_urgentes = 1 OR base.custo_total >= 30000 THEN 'alto'
        ELSE 'moderado'
    END AS faixa_risco
FROM (
    SELECT
        e_base.atendimento_id,
        e_base.unidade_id,
        e_base.unidade_nome,
        e_base.medico_nome,
        e_base.paciente_id,
        e_base.data_atendimento,
        e_base.mes_ref,
        e_base.custo_atendimento,
        (SELECT COUNT(*) FROM exames e WHERE e.atendimento_id = e_base.atendimento_id) AS qtd_exames,
        (SELECT COUNT(*) FROM exames e WHERE e.atendimento_id = e_base.atendimento_id AND e.urgente = 1) AS qtd_exames_urgentes,
        (SELECT COALESCE(SUM(e.custo_centavos), 0) FROM exames e WHERE e.atendimento_id = e_base.atendimento_id) AS custo_exames,
        (SELECT COALESCE(SUM(e.custo_centavos), 0) FROM exames e WHERE e.atendimento_id = e_base.atendimento_id AND e.urgente = 1) AS custo_exames_urgentes,
        CASE
            WHEN (SELECT COUNT(*) FROM exames e WHERE e.atendimento_id = e_base.atendimento_id) >= 3
            THEN ((SELECT COALESCE(SUM(e.custo_centavos), 0) FROM exames e WHERE e.atendimento_id = e_base.atendimento_id) * 10 + 50) / 100
            ELSE 0
        END AS desconto_exames,
        CASE
            WHEN (SELECT COUNT(*) FROM exames e WHERE e.atendimento_id = e_base.atendimento_id AND e.urgente = 1) >= 3 THEN 4000
            WHEN (SELECT COUNT(*) FROM exames e WHERE e.atendimento_id = e_base.atendimento_id AND e.urgente = 1) >= 1 THEN 2500
            ELSE 0
        END AS taxa_urgencia,
        e_base.custo_atendimento
          + (SELECT COALESCE(SUM(e.custo_centavos), 0) FROM exames e WHERE e.atendimento_id = e_base.atendimento_id)
          - CASE
                WHEN (SELECT COUNT(*) FROM exames e WHERE e.atendimento_id = e_base.atendimento_id) >= 3
                THEN ((SELECT COALESCE(SUM(e.custo_centavos), 0) FROM exames e WHERE e.atendimento_id = e_base.atendimento_id) * 10 + 50) / 100
                ELSE 0
            END
          + CASE
                WHEN (SELECT COUNT(*) FROM exames e WHERE e.atendimento_id = e_base.atendimento_id AND e.urgente = 1) >= 3 THEN 4000
                WHEN (SELECT COUNT(*) FROM exames e WHERE e.atendimento_id = e_base.atendimento_id AND e.urgente = 1) >= 1 THEN 2500
                ELSE 0
            END AS custo_total
    FROM vw_atendimentos_elegiveis e_base
    WHERE e_base.custo_atendimento >= 20000
       OR EXISTS (SELECT 1 FROM exames e WHERE e.atendimento_id = e_base.atendimento_id AND e.urgente = 1)
) AS base;
