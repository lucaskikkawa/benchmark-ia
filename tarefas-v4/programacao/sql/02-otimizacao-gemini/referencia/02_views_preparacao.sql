-- Etapa 2: Views intermediárias de filtragem, normalização e métricas

DROP VIEW IF EXISTS vw_metricas_atendimento;
DROP VIEW IF EXISTS vw_atendimentos_elegiveis;

CREATE VIEW vw_atendimentos_elegiveis AS
SELECT
    a.id AS atendimento_id,
    u.id AS unidade_id,
    TRIM(u.nome) AS unidade_nome,
    m.id AS medico_id,
    TRIM(m.nome) AS medico_nome,
    a.paciente_id,
    a.data_atendimento,
    substr(a.data_atendimento, 1, 7) AS mes_ref,
    a.duracao_min,
    a.custo_centavos AS custo_atendimento
FROM unidades u
JOIN medicos m
  ON m.especialidade = 'Cardiologia'
JOIN atendimentos a
  ON a.unidade_id = u.id
 AND a.medico_id = m.id
 AND a.status = 'concluido'
 AND a.data_atendimento >= '2024-01-01 00:00:00'
 AND a.data_atendimento < '2024-03-01 00:00:00'
 AND a.duracao_min >= 20
 AND a.duracao_min <= 180
WHERE u.cidade = 'São Paulo';

CREATE VIEW vw_metricas_atendimento AS
WITH exames_agregados AS (
    SELECT
        e.atendimento_id,
        e.unidade_id,
        e.unidade_nome,
        e.medico_id,
        e.medico_nome,
        e.paciente_id,
        e.data_atendimento,
        e.mes_ref,
        e.duracao_min,
        e.custo_atendimento,
        COUNT(ex.atendimento_id) AS qtd_exames,
        COALESCE(SUM(CASE WHEN ex.urgente = 1 THEN 1 ELSE 0 END), 0) AS qtd_exames_urgentes,
        COUNT(DISTINCT UPPER(TRIM(ex.tipo))) AS qtd_tipos_exames_distintos,
        COALESCE(SUM(ex.custo_centavos), 0) AS custo_exames,
        COALESCE(SUM(CASE WHEN ex.urgente = 1 THEN ex.custo_centavos ELSE 0 END), 0) AS custo_exames_urgentes
    FROM vw_atendimentos_elegiveis e
    LEFT JOIN exames ex
      ON ex.atendimento_id = e.atendimento_id
    GROUP BY
        e.atendimento_id, e.unidade_id, e.unidade_nome, e.medico_id, e.medico_nome,
        e.paciente_id, e.data_atendimento, e.mes_ref, e.duracao_min, e.custo_atendimento
),
componentes AS (
    SELECT
        ea.*,
        CASE WHEN ea.qtd_exames >= 3 THEN (ea.custo_exames * 10 + 50) / 100 ELSE 0 END AS desconto_exames,
        CASE
            WHEN ea.qtd_exames_urgentes >= 3 THEN 4000
            WHEN ea.qtd_exames_urgentes >= 1 THEN 2500
            ELSE 0
        END AS taxa_urgencia,
        CASE WHEN ea.qtd_tipos_exames_distintos >= 3 AND ea.duracao_min >= 90 THEN 1500 ELSE 0 END AS adicional_complexidade
    FROM exames_agregados ea
    WHERE ea.custo_atendimento >= 20000
       OR ea.qtd_exames_urgentes >= 1
),
totais AS (
    SELECT
        c.*,
        c.custo_atendimento + c.custo_exames - c.desconto_exames + c.taxa_urgencia + c.adicional_complexidade AS custo_total
    FROM componentes c
)
SELECT
    atendimento_id,
    unidade_id,
    unidade_nome,
    medico_id,
    medico_nome,
    paciente_id,
    data_atendimento,
    mes_ref,
    custo_atendimento,
    qtd_exames,
    qtd_exames_urgentes,
    qtd_tipos_exames_distintos,
    custo_exames,
    custo_exames_urgentes,
    desconto_exames,
    taxa_urgencia,
    adicional_complexidade,
    custo_total,
    CASE WHEN custo_total = 0 THEN 0.0 ELSE ROUND(100.0 * custo_exames / custo_total, 2) END AS pct_exames_custo,
    CASE
        WHEN qtd_exames_urgentes >= 2 OR custo_total >= 50000 THEN 'critico'
        WHEN qtd_exames_urgentes = 1 OR custo_total >= 30000 THEN 'alto'
        ELSE 'moderado'
    END AS faixa_risco
FROM totais;
