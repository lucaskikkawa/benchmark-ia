SELECT
    a.id AS atendimento_id,
    a.data_atendimento,
    m.nome AS medico_nome,
    u.nome AS unidade_nome,
    a.custo_centavos AS custo_atendimento,
    (SELECT COUNT(*) FROM exames e WHERE e.atendimento_id = a.id) AS qtd_exames,
    (SELECT COALESCE(SUM(e.custo_centavos), 0) FROM exames e WHERE e.atendimento_id = a.id) AS custo_exames,
    a.custo_centavos + (SELECT COALESCE(SUM(e.custo_centavos), 0) FROM exames e WHERE e.atendimento_id = a.id) AS custo_total
FROM atendimentos a
JOIN medicos m ON m.id = a.medico_id
JOIN unidades u ON u.id = a.unidade_id
WHERE a.status = 'concluido'
  AND m.especialidade = 'Cardiologia'
  AND strftime('%Y-%m', a.data_atendimento) = '2025-06'
ORDER BY a.data_atendimento DESC, a.id DESC
LIMIT 50;
