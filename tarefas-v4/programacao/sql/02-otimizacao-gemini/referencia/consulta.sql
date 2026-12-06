WITH top_atendimentos AS (
    SELECT
        a.id AS atendimento_id,
        a.data_atendimento,
        m.nome AS medico_nome,
        u.nome AS unidade_nome,
        a.custo_centavos AS custo_atendimento
    FROM atendimentos a
    JOIN medicos m ON m.id = a.medico_id
    JOIN unidades u ON u.id = a.unidade_id
    WHERE a.status = 'concluido'
      AND m.especialidade = 'Cardiologia'
      AND a.data_atendimento >= '2025-06-01 00:00:00'
      AND a.data_atendimento < '2025-07-01 00:00:00'
    ORDER BY a.data_atendimento DESC, a.id DESC
    LIMIT 50
)
SELECT
    t.atendimento_id,
    t.data_atendimento,
    t.medico_nome,
    t.unidade_nome,
    t.custo_atendimento,
    COUNT(e.id) AS qtd_exames,
    COALESCE(SUM(e.custo_centavos), 0) AS custo_exames,
    t.custo_atendimento + COALESCE(SUM(e.custo_centavos), 0) AS custo_total
FROM top_atendimentos t
LEFT JOIN exames e ON e.atendimento_id = t.atendimento_id
GROUP BY
    t.atendimento_id,
    t.data_atendimento,
    t.medico_nome,
    t.unidade_nome,
    t.custo_atendimento
ORDER BY t.data_atendimento DESC, t.atendimento_id DESC;
