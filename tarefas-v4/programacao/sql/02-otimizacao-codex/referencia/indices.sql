CREATE INDEX IF NOT EXISTS idx_envios_entregues_centro_horario
    ON envios (centro COLLATE NOCASE, ocorrido_em DESC, id DESC)
    WHERE situacao = 'entregue';
