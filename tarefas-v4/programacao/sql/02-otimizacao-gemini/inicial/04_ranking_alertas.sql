-- Versão legada: painel incompleto, sem recorrência de pacientes nem ranking mensal.

SELECT
    unidade_id,
    unidade_nome,
    mes_ref,
    COUNT(*) AS total_atendimentos,
    SUM(custo_total) AS custo_total_acumulado
FROM vw_metricas_atendimento
GROUP BY unidade_id, unidade_nome, mes_ref
ORDER BY mes_ref ASC, unidade_id ASC;
