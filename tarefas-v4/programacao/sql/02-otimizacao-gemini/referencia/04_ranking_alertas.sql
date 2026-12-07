-- Etapa 4: Painel consolidado de alertas, episódios críticos, concentração médica e ranking
-- Consome exclusivamente a view vw_metricas_atendimento.

WITH metricas_base AS MATERIALIZED (
    SELECT
        atendimento_id, unidade_id, unidade_nome, medico_id, mes_ref,
        paciente_id, data_atendimento, desconto_exames, taxa_urgencia, custo_total, faixa_risco
    FROM vw_metricas_atendimento
),
com_dias AS (
    SELECT
        m.*,
        CAST(
            julianday(substr(m.data_atendimento, 1, 10))
            - julianday(substr(LAG(m.data_atendimento) OVER (PARTITION BY m.paciente_id ORDER BY m.data_atendimento ASC, m.atendimento_id ASC), 1, 10))
            AS INTEGER
        ) AS dias_desde_anterior
    FROM metricas_base m
),
com_episodio AS (
    SELECT
        d.*,
        CASE WHEN d.dias_desde_anterior IS NOT NULL AND d.dias_desde_anterior <= 7 THEN 1 ELSE 0 END AS retorno_rapido,
        SUM(CASE WHEN d.dias_desde_anterior IS NULL OR d.dias_desde_anterior > 7 THEN 1 ELSE 0 END) OVER (
            PARTITION BY d.paciente_id
            ORDER BY d.data_atendimento ASC, d.atendimento_id ASC
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS num_episodio_paciente
    FROM com_dias d
),
episodios_criticos AS (
    SELECT paciente_id, num_episodio_paciente
    FROM com_episodio
    GROUP BY paciente_id, num_episodio_paciente
    HAVING COUNT(*) >= 2 AND SUM(custo_total) >= 80000
),
episodios_por_unidade_mes AS (
    SELECT unidade_id, mes_ref, COUNT(*) AS qtd_episodios_criticos
    FROM (
        SELECT DISTINCT ce.unidade_id, ce.mes_ref, ce.paciente_id, ce.num_episodio_paciente
        FROM com_episodio ce
        JOIN episodios_criticos ec
          ON ec.paciente_id = ce.paciente_id
         AND ec.num_episodio_paciente = ce.num_episodio_paciente
    )
    GROUP BY unidade_id, mes_ref
),
concentracao_medico AS (
    SELECT unidade_id, mes_ref, MAX(custo_medico) AS max_custo_medico
    FROM (
        SELECT unidade_id, mes_ref, medico_id, SUM(custo_total) AS custo_medico
        FROM metricas_base
        GROUP BY unidade_id, mes_ref, medico_id
    )
    GROUP BY unidade_id, mes_ref
),
recorrencia_pacientes AS (
    SELECT unidade_id, mes_ref, COUNT(*) AS qtd_pacientes_recorrentes
    FROM (
        SELECT unidade_id, mes_ref, paciente_id
        FROM metricas_base
        GROUP BY unidade_id, mes_ref, paciente_id
        HAVING COUNT(*) >= 2
    )
    GROUP BY unidade_id, mes_ref
),
agregado_unidade_mes AS (
    SELECT
        unidade_id,
        unidade_nome,
        mes_ref,
        COUNT(*) AS total_atendimentos,
        SUM(CASE WHEN faixa_risco = 'critico' THEN 1 ELSE 0 END) AS qtd_criticos,
        SUM(CASE WHEN faixa_risco = 'alto' THEN 1 ELSE 0 END) AS qtd_altos,
        SUM(CASE WHEN faixa_risco = 'moderado' THEN 1 ELSE 0 END) AS qtd_moderados,
        SUM(custo_total) AS custo_total_acumulado,
        SUM(desconto_exames) AS desconto_total_acumulado,
        ROUND(1.0 * SUM(custo_total) / COUNT(*), 2) AS ticket_medio,
        ROUND(1.0 * SUM(taxa_urgencia) / COUNT(*), 2) AS taxa_urgencia_media,
        COUNT(DISTINCT paciente_id) AS qtd_pacientes_unicos,
        SUM(retorno_rapido) AS qtd_retornos_rapidos
    FROM com_episodio
    GROUP BY unidade_id, unidade_nome, mes_ref
),
indicadores AS (
    SELECT
        a.*,
        ROUND(100.0 * a.qtd_criticos / a.total_atendimentos, 2) AS pct_criticos,
        COALESCE(r.qtd_pacientes_recorrentes, 0) AS qtd_pacientes_recorrentes,
        COALESCE(ep.qtd_episodios_criticos, 0) AS qtd_episodios_criticos,
        CASE
            WHEN a.custo_total_acumulado = 0 THEN 0.0
            ELSE ROUND(100.0 * COALESCE(cm.max_custo_medico, 0) / a.custo_total_acumulado, 2)
        END AS pct_concentracao_medico_lider,
        LAG(a.custo_total_acumulado) OVER (PARTITION BY a.unidade_id ORDER BY a.mes_ref ASC) AS custo_mes_anterior
    FROM agregado_unidade_mes a
    LEFT JOIN recorrencia_pacientes r ON r.unidade_id = a.unidade_id AND r.mes_ref = a.mes_ref
    LEFT JOIN episodios_por_unidade_mes ep ON ep.unidade_id = a.unidade_id AND ep.mes_ref = a.mes_ref
    LEFT JOIN concentracao_medico cm ON cm.unidade_id = a.unidade_id AND cm.mes_ref = a.mes_ref
),
com_variacao AS (
    SELECT
        i.*,
        CASE
            WHEN i.custo_mes_anterior IS NULL OR i.custo_mes_anterior = 0 THEN NULL
            ELSE ROUND(100.0 * (i.custo_total_acumulado - i.custo_mes_anterior) / i.custo_mes_anterior, 2)
        END AS variacao_custo_mes_pct
    FROM indicadores i
),
classificado AS (
    SELECT
        v.*,
        CASE
            WHEN v.pct_criticos >= 40.0
              OR v.qtd_criticos >= 5
              OR v.custo_total_acumulado >= 300000
              OR v.qtd_retornos_rapidos >= 3
              OR v.qtd_episodios_criticos >= 2 THEN 'vermelho'
            WHEN v.pct_criticos >= 20.0
              OR v.qtd_pacientes_recorrentes >= 2
              OR v.ticket_medio >= 35000.0
              OR v.qtd_retornos_rapidos >= 1
              OR v.variacao_custo_mes_pct >= 50.0
              OR v.qtd_episodios_criticos >= 1
              OR (v.total_atendimentos >= 3 AND v.pct_concentracao_medico_lider >= 70.0) THEN 'amarelo'
            ELSE 'verde'
        END AS nivel_alerta
    FROM com_variacao v
),
ranqueado AS (
    SELECT
        c.*,
        ROW_NUMBER() OVER (
            PARTITION BY c.mes_ref
            ORDER BY CASE c.nivel_alerta WHEN 'vermelho' THEN 1 WHEN 'amarelo' THEN 2 ELSE 3 END ASC,
                     c.custo_total_acumulado DESC, c.qtd_criticos DESC, c.unidade_id ASC
        ) AS rank_mes
    FROM classificado c
)
SELECT
    unidade_id, unidade_nome, mes_ref, total_atendimentos, qtd_criticos, qtd_altos, qtd_moderados,
    pct_criticos, custo_total_acumulado, desconto_total_acumulado, ticket_medio, taxa_urgencia_media,
    qtd_pacientes_unicos, qtd_pacientes_recorrentes, qtd_retornos_rapidos, qtd_episodios_criticos,
    pct_concentracao_medico_lider, variacao_custo_mes_pct, nivel_alerta, rank_mes
FROM ranqueado
ORDER BY mes_ref ASC, rank_mes ASC;
