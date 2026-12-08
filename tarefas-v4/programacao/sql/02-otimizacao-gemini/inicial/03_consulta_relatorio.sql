-- Versão legada: ordenação alfabética incorreta e sem colunas analíticas por unidade.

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
    faixa_risco
FROM vw_metricas_atendimento
ORDER BY
    faixa_risco ASC,
    custo_total DESC,
    atendimento_id DESC
LIMIT 50;
