CREATE INDEX IF NOT EXISTS idx_medicos_especialidade
    ON medicos (especialidade, id, nome);

CREATE INDEX IF NOT EXISTS idx_atendimentos_status_data
    ON atendimentos (status, data_atendimento DESC, id DESC);

CREATE INDEX IF NOT EXISTS idx_atendimentos_medico_status_data
    ON atendimentos (medico_id, status, data_atendimento DESC, id DESC);

CREATE INDEX IF NOT EXISTS idx_exames_atendimento_custo
    ON exames (atendimento_id, custo_centavos);
