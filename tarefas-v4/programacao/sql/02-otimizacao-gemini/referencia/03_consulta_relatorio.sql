-- Etapa 3: Relatório detalhado Top 50 de atendimentos críticos e de alto custo
-- Consome exclusivamente a view vw_metricas_atendimento.

WITH base_priorizada AS (
    SELECT
        atendimento_id, unidade_id, unidade_nome, medico_nome, paciente_id,
        data_atendimento, mes_ref, custo_atendimento, qtd_exames, qtd_exames_urgentes,
        custo_exames, custo_exames_urgentes, desconto_exames, custo_total, pct_exames_custo, faixa_risco,
        CASE faixa_risco WHEN 'critico' THEN 1 WHEN 'alto' THEN 2 ELSE 3 END AS prioridade_risco
    FROM vw_metricas_atendimento
),
com_paciente AS (
    SELECT
        b.*,
        CAST(
            julianday(substr(b.data_atendimento, 1, 10))
            - julianday(substr(LAG(b.data_atendimento) OVER (PARTITION BY b.paciente_id ORDER BY b.data_atendimento ASC, b.atendimento_id ASC), 1, 10))
            AS INTEGER
        ) AS dias_desde_anterior_paciente
    FROM base_priorizada b
),
com_episodio AS (
    SELECT
        p.*,
        CASE WHEN p.dias_desde_anterior_paciente IS NOT NULL AND p.dias_desde_anterior_paciente <= 7 THEN 1 ELSE 0 END AS retorno_rapido,
        SUM(CASE WHEN p.dias_desde_anterior_paciente IS NULL OR p.dias_desde_anterior_paciente > 7 THEN 1 ELSE 0 END) OVER (
            PARTITION BY p.paciente_id
            ORDER BY p.data_atendimento ASC, p.atendimento_id ASC
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS num_episodio_paciente
    FROM com_paciente p
),
enriquecido AS (
    SELECT
        e.*,
        ROW_NUMBER() OVER (
            PARTITION BY e.unidade_id
            ORDER BY e.prioridade_risco ASC, e.custo_total DESC, e.qtd_exames_urgentes DESC, e.data_atendimento DESC, e.atendimento_id DESC
        ) AS rank_unidade,
        ROUND(e.custo_total - AVG(e.custo_total) OVER (PARTITION BY e.unidade_id), 2) AS desvio_media_unidade,
        ROW_NUMBER() OVER (
            PARTITION BY e.paciente_id, e.num_episodio_paciente
            ORDER BY e.data_atendimento ASC, e.atendimento_id ASC
        ) AS ordem_no_episodio,
        SUM(e.custo_total) OVER (
            PARTITION BY e.paciente_id, e.num_episodio_paciente
            ORDER BY e.data_atendimento ASC, e.atendimento_id ASC
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS custo_acumulado_episodio
    FROM com_episodio e
)
SELECT
    atendimento_id,
    data_atendimento,
    mes_ref,
    medico_nome,
    unidade_nome,
    custo_atendimento,
    qtd_exames,
    qtd_exames_urgentes,
    custo_exames,
    custo_exames_urgentes,
    desconto_exames,
    custo_total,
    pct_exames_custo,
    faixa_risco,
    rank_unidade,
    desvio_media_unidade,
    dias_desde_anterior_paciente,
    retorno_rapido,
    ordem_no_episodio,
    custo_acumulado_episodio
FROM enriquecido
ORDER BY
    prioridade_risco ASC,
    custo_total DESC,
    qtd_exames_urgentes DESC,
    data_atendimento DESC,
    atendimento_id DESC
LIMIT 50;
