-- Campeonato de futebol (SQLite), versão 1. Não altere este arquivo.
CREATE TABLE times (
    id     INTEGER PRIMARY KEY,
    nome   TEXT NOT NULL UNIQUE,
    cidade TEXT NOT NULL
);

CREATE TABLE jogadores (
    id      INTEGER PRIMARY KEY,
    nome    TEXT NOT NULL,
    time_id INTEGER NOT NULL REFERENCES times(id)
);

-- placar: NULL = partida ainda não realizada;
--         '<gols do mandante>x<gols do visitante>' (ex.: '2x1', '10x0');
--         'WO-M' = o mandante não compareceu; 'WO-V' = o visitante não compareceu.
-- Cada time joga no máximo uma partida por rodada.
CREATE TABLE partidas (
    id           INTEGER PRIMARY KEY,
    rodada       INTEGER NOT NULL,
    mandante_id  INTEGER NOT NULL REFERENCES times(id),
    visitante_id INTEGER NOT NULL REFERENCES times(id),
    placar       TEXT
);

-- contra = 1: gol contra (o jogador marcou contra o próprio time).
CREATE TABLE gols (
    id         INTEGER PRIMARY KEY,
    partida_id INTEGER NOT NULL REFERENCES partidas(id),
    jogador_id INTEGER NOT NULL REFERENCES jogadores(id),
    minuto     INTEGER NOT NULL,
    contra     INTEGER NOT NULL DEFAULT 0
);
