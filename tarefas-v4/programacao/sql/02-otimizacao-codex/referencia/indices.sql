CREATE INDEX IF NOT EXISTS idx_envios_situacao_centro_horario
ON envios (
    situacao,
    centro COLLATE NOCASE,
    ocorrido_em DESC,
    id DESC,
    peso_g
);
