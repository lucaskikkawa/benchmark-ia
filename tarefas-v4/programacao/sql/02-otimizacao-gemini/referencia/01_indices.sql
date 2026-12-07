-- Etapa 1: Índices compostos, parciais e de cobertura para o pipeline hospitalar

-- Cobertura em unidades para filtro exato por cidade ('São Paulo')
CREATE INDEX IF NOT EXISTS idx_unidades_cidade_id_nome
    ON unidades (cidade, id, nome);

-- Cobertura em médicos para filtro por especialidade ('Cardiologia')
CREATE INDEX IF NOT EXISTS idx_medicos_especialidade_id_nome
    ON medicos (especialidade, id, nome);

-- Índice parcial e de cobertura em atendimentos concluídos, alinhado às junções
-- por unidade/médico, intervalo sargable de data e filtro de duração
CREATE INDEX IF NOT EXISTS idx_atendimentos_concluidos_cobertura
    ON atendimentos (
        unidade_id,
        medico_id,
        data_atendimento,
        duracao_min,
        custo_centavos,
        paciente_id
    )
    WHERE status = 'concluido';

-- Cobertura em exames para agregação por atendimento em passagem única (incluindo tipo)
CREATE INDEX IF NOT EXISTS idx_exames_atendimento_urgente_custo
    ON exames (atendimento_id, urgente, custo_centavos, tipo);
