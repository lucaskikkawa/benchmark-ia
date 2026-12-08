-- Migração v1 -> v2: placar em texto vira colunas numéricas (W.O. com placar oficial) + punições.
BEGIN;

ALTER TABLE partidas ADD COLUMN gols_mandante INTEGER;
ALTER TABLE partidas ADD COLUMN gols_visitante INTEGER;
ALTER TABLE partidas ADD COLUMN wo INTEGER REFERENCES times(id);

UPDATE partidas
SET gols_mandante  = CAST(substr(placar, 1, instr(placar, 'x') - 1) AS INTEGER),
    gols_visitante = CAST(substr(placar, instr(placar, 'x') + 1) AS INTEGER)
WHERE placar LIKE '%x%';

UPDATE partidas SET gols_mandante = 0, gols_visitante = 3, wo = mandante_id WHERE placar = 'WO-M';
UPDATE partidas SET gols_mandante = 3, gols_visitante = 0, wo = visitante_id WHERE placar = 'WO-V';

ALTER TABLE partidas DROP COLUMN placar;

CREATE TABLE punicoes (
    id      INTEGER PRIMARY KEY,
    time_id INTEGER NOT NULL REFERENCES times(id),
    pontos  INTEGER NOT NULL CHECK (pontos > 0),
    motivo  TEXT NOT NULL
);

COMMIT;
