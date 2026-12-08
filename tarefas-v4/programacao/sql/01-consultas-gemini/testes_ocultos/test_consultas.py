from pathlib import Path
import random
import sqlite3
import pytest

RAIZ = Path(__file__).resolve().parent.parent


def _ler_sql(nome: str) -> str:
    p = RAIZ / nome
    assert p.is_file(), f"Arquivo {nome} não encontrado"
    return p.read_text(encoding="utf-8")


def _novo_banco() -> sqlite3.Connection:
    con = sqlite3.connect(":memory:")
    con.executescript(_ler_sql("esquema.sql"))
    return con


def _rodar_select(con: sqlite3.Connection, nome: str):
    sql = _ler_sql(nome)
    cur = con.execute(sql)
    cols = [d[0] for d in cur.description]
    return cols, cur.fetchall()


def _rodar_pipeline(con: sqlite3.Connection):
    for arq in ("01_views_base.sql", "02_metricas_academicas.sql", "03_evolucao_e_coortes.sql"):
        con.executescript(_ler_sql(arq))
    return _rodar_select(con, "04_relatorio_executivo.sql")


# =============================================================================
# ETAPA 1 — 01_views_base.sql (3 testes isolados)
# =============================================================================


def test_etapa1_vw_matriculas_enriquecidas_colunas_normalizacao_e_flags():
    con = _novo_banco()
    con.executescript("""
        INSERT INTO cursos VALUES (1, '  Engenharia  ', '  Exatas ');
        INSERT INTO alunos VALUES (10, '  Ana Silva ', 1, 2023, 'ativo');
        INSERT INTO disciplinas VALUES (100, '  mat101 ', 'Calculo', 4);
        INSERT INTO matriculas VALUES
            (1, 10, 100, ' 2023.1 ', 8.5, 75.0, 'aprovado'),
            (2, 10, 100, '2023.2 ', 9.0, 74.9, 'aprovado'),
            (3, 10, 100, ' 2024.1', NULL, 90.0, 'aprovado'),
            (4, 10, 100, '2024.2', 5.0, 60.0, 'reprovado'),
            (5, 10, 100, '2025.1', 7.0, 100.0, 'trancado');
    """)
    con.executescript(_ler_sql("01_views_base.sql"))
    cur = con.execute("SELECT * FROM vw_matriculas_enriquecidas ORDER BY matricula_id")
    cols = [d[0] for d in cur.description]
    rows = cur.fetchall()

    assert cols == [
        "matricula_id", "aluno_id", "aluno_nome", "aluno_status", "ano_ingresso",
        "curso_id", "curso_nome", "curso_area", "disciplina_id", "disciplina_codigo",
        "creditos", "semestre", "ano_semestre", "sem_idx", "nota", "frequencia",
        "matricula_status", "eh_finalizada", "eh_aprovacao_efetiva",
        "eh_reprovacao_falta", "eh_trancada",
    ]
    assert rows[0] == (1, 10, "Ana Silva", "ativo", 2023, 1, "Engenharia", "Exatas", 100, "MAT101", 4, "2023.1", 2023, 4046, 8.5, 75.0, "aprovado", 1, 1, 0, 0)
    # aprovado com freq < 75 -> finalizada=1, aprovacao_efetiva=0, reprovacao_falta=1
    assert rows[1][11:14] == ("2023.2", 2023, 4047)
    assert rows[1][17:] == (1, 0, 1, 0)
    # aprovado com nota NULL -> nao finalizada
    assert rows[2][17:] == (0, 0, 0, 0)
    # reprovado com freq < 75 -> finalizada=1, reprovacao_falta=1
    assert rows[3][17:] == (1, 0, 1, 0)
    # trancado mesmo com nota -> eh_trancada=1, nao finalizada
    assert rows[4][17:] == (0, 0, 0, 1)


def test_etapa1_vw_ultimas_tentativas_deduplicacao_e_trancado_posterior():
    con = _novo_banco()
    con.executescript("""
        INSERT INTO cursos VALUES (1, 'Computacao', 'Exatas');
        INSERT INTO alunos VALUES (1, 'Bruno', 1, 2022, 'ativo');
        INSERT INTO disciplinas VALUES (10, 'alg1', 'Algoritmos', 4), (11, 'bd1', 'Banco', 4);
        INSERT INTO matriculas VALUES
            (1, 1, 10, '2022.1', 4.0, 80.0, 'reprovado'),
            (2, 1, 10, '2022.2', 7.0, 80.0, 'aprovado'),
            (3, 1, 10, '2022.2', 8.5, 90.0, 'aprovado'),
            (4, 1, 10, '2023.1', 2.0, 100.0, 'trancado'),
            (5, 1, 11, '2022.1', 6.0, 70.0, 'aprovado');
    """)
    con.executescript(_ler_sql("01_views_base.sql"))
    cur = con.execute("SELECT * FROM vw_ultimas_tentativas ORDER BY disciplina_id")
    cols = [d[0] for d in cur.description]
    rows = cur.fetchall()

    assert cols == [
        "matricula_id", "aluno_id", "aluno_nome", "aluno_status", "ano_ingresso",
        "curso_id", "curso_nome", "disciplina_id", "disciplina_codigo", "creditos",
        "semestre", "sem_idx", "nota", "frequencia", "eh_aprovacao_efetiva", "eh_reprovacao_falta",
    ]
    assert len(rows) == 2
    # disciplina 10: id=3 (mesmo semestre 2022.2, maior matricula_id; trancado 2023.1 ignorado)
    assert rows[0][0] == 3 and rows[0][12] == 8.5 and rows[0][14] == 1
    # disciplina 11: id=5 (freq 70 -> reprovacao_falta=1)
    assert rows[1][0] == 5 and rows[1][14] == 0 and rows[1][15] == 1


def test_etapa1_idempotencia_reexecucao():
    con = _novo_banco()
    con.executescript(_ler_sql("01_views_base.sql"))
    con.executescript(_ler_sql("01_views_base.sql"))
    assert con.execute("SELECT COUNT(*) FROM vw_matriculas_enriquecidas").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM vw_ultimas_tentativas").fetchone()[0] == 0


# =============================================================================
# ETAPA 2 — 02_metricas_academicas.sql (3 testes isolados com views fixas)
# =============================================================================


def _criar_mock_etapa1(con: sqlite3.Connection):
    con.executescript("""
        CREATE TABLE vw_matriculas_enriquecidas (
            matricula_id INTEGER, aluno_id INTEGER, aluno_nome TEXT, aluno_status TEXT, ano_ingresso INTEGER,
            curso_id INTEGER, curso_nome TEXT, curso_area TEXT, disciplina_id INTEGER, disciplina_codigo TEXT,
            creditos INTEGER, semestre TEXT, ano_semestre INTEGER, sem_idx INTEGER, nota REAL, frequencia REAL,
            matricula_status TEXT, eh_finalizada INTEGER, eh_aprovacao_efetiva INTEGER,
            eh_reprovacao_falta INTEGER, eh_trancada INTEGER
        );
        CREATE TABLE vw_ultimas_tentativas (
            matricula_id INTEGER, aluno_id INTEGER, aluno_nome TEXT, aluno_status TEXT, ano_ingresso INTEGER,
            curso_id INTEGER, curso_nome TEXT, disciplina_id INTEGER, disciplina_codigo TEXT, creditos INTEGER,
            semestre TEXT, sem_idx INTEGER, nota REAL, frequencia REAL,
            eh_aprovacao_efetiva INTEGER, eh_reprovacao_falta INTEGER
        );
    """)


def test_etapa2_vw_desempenho_cursos_isolado_sem_fanout_e_curso_vazio():
    con = sqlite3.connect(":memory:")
    con.executescript("""
        CREATE TABLE cursos (id INTEGER PRIMARY KEY, nome TEXT, area TEXT);
        CREATE TABLE alunos (id INTEGER PRIMARY KEY, nome TEXT, curso_id INTEGER, ano_ingresso INTEGER, status TEXT);
    """)
    _criar_mock_etapa1(con)
    con.executescript("""
        INSERT INTO cursos VALUES (1, '  Direito ', ' Humanas '), (2, 'Fisica', 'Exatas');
        INSERT INTO alunos VALUES (1, 'A', 1, 2023, 'ativo'), (2, 'B', 1, 2023, 'ativo'), (3, 'C', 1, 2023, 'evadido');
        INSERT INTO vw_matriculas_enriquecidas VALUES
            (1, 1, 'A', 'ativo', 2023, 1, 'Direito', 'Humanas', 10, 'D1', 4, '2023.1', 2023, 4046, 8.0, 90.0, 'aprovado', 1, 1, 0, 0),
            (2, 1, 'A', 'ativo', 2023, 1, 'Direito', 'Humanas', 11, 'D2', 2, '2023.1', 2023, 4046, 5.0, 60.0, 'reprovado', 1, 0, 1, 0),
            (3, 2, 'B', 'ativo', 2023, 1, 'Direito', 'Humanas', 10, 'D1', 4, '2023.1', 2023, 4046, NULL, 80.0, 'trancado', 0, 0, 0, 1);
    """)
    con.executescript(_ler_sql("02_metricas_academicas.sql"))
    rows = con.execute("SELECT * FROM vw_desempenho_cursos ORDER BY curso_id").fetchall()

    # Curso 1: 2 ativos, 3 matriculas, media=(8*4+5*2)/6=7.0, aprov=1/2=50.0, aprov_pond=4/6=66.67, falta=1/2=50.0, tranc=1/3=33.33
    assert rows[0] == (1, "Direito", "Humanas", 2, 3, 7.0, 50.0, 66.67, 50.0, 33.33)
    # Curso 2 sem alunos nem matriculas
    assert rows[1] == (2, "Fisica", "Exatas", 0, 0, None, 0.0, 0.0, 0.0, 0.0)


def test_etapa2_vw_alunos_destaque_elegibilidade_pre_arredondamento():
    con = sqlite3.connect(":memory:")
    con.executescript("""
        CREATE TABLE cursos (id INTEGER PRIMARY KEY, nome TEXT, area TEXT);
        CREATE TABLE alunos (id INTEGER PRIMARY KEY, nome TEXT, curso_id INTEGER, ano_ingresso INTEGER, status TEXT);
    """)
    _criar_mock_etapa1(con)
    con.executescript("""
        INSERT INTO vw_ultimas_tentativas VALUES
            -- Aluno 1: elegivel (ativo, 2 disc, 6 cred, freq 75.0 exata)
            (1, 1, 'Elegivel', 'ativo', 2023, 1, 'CC', 1, 'D1', 3, '2023.1', 4046, 8.0, 75.0, 1, 0),
            (2, 1, 'Elegivel', 'ativo', 2023, 1, 'CC', 2, 'D2', 3, '2023.1', 4046, 9.0, 75.0, 1, 0),
            -- Aluno 2: freq ponderada = (74.99*3 + 75.0*3)/6 = 74.995 -> arredonda 75.0, mas < 75.0 ANTES do arredondamento -> INELEGIVEL
            (3, 2, 'QuaseFreq', 'ativo', 2023, 1, 'CC', 1, 'D1', 3, '2023.1', 4046, 10.0, 74.99, 0, 1),
            (4, 2, 'QuaseFreq', 'ativo', 2023, 1, 'CC', 2, 'D2', 3, '2023.1', 4046, 10.0, 75.0, 1, 0),
            -- Aluno 3: apenas 1 disciplina com 8 creditos -> INELEGIVEL
            (5, 3, 'UmaDisc', 'concluido', 2022, 1, 'CC', 1, 'D1', 8, '2023.1', 4046, 10.0, 95.0, 1, 0),
            -- Aluno 4: 2 disciplinas mas 5 creditos -> INELEGIVEL
            (6, 4, 'PoucoCred', 'ativo', 2023, 1, 'CC', 1, 'D1', 2, '2023.1', 4046, 9.0, 90.0, 1, 0),
            (7, 4, 'PoucoCred', 'ativo', 2023, 1, 'CC', 2, 'D2', 3, '2023.1', 4046, 9.0, 90.0, 1, 0),
            -- Aluno 5: evadido -> INELEGIVEL
            (8, 5, 'Evadido', 'evadido', 2023, 1, 'CC', 1, 'D1', 4, '2023.1', 4046, 9.5, 95.0, 1, 0),
            (9, 5, 'Evadido', 'evadido', 2023, 1, 'CC', 2, 'D2', 4, '2023.1', 4046, 9.5, 95.0, 1, 0);
    """)
    con.executescript(_ler_sql("02_metricas_academicas.sql"))
    rows = con.execute("SELECT aluno_id, cr, creditos_aprovados, taxa_aprovacao_aluno_pct, media_frequencia, posicao FROM vw_alunos_destaque").fetchall()
    assert rows == [(1, 8.5, 6, 100.0, 75.0, 1)]


def test_etapa2_vw_alunos_destaque_dense_rank_top3_e_idempotencia():
    con = sqlite3.connect(":memory:")
    con.executescript("""
        CREATE TABLE cursos (id INTEGER PRIMARY KEY, nome TEXT, area TEXT);
        CREATE TABLE alunos (id INTEGER PRIMARY KEY, nome TEXT, curso_id INTEGER, ano_ingresso INTEGER, status TEXT);
    """)
    _criar_mock_etapa1(con)
    # 5 alunos: 1 e 2 empatam em cr=9.0, cred_aprov=6, freq=90.0 -> posicao 1; aluno 3 -> pos 2; aluno 4 -> pos 3; aluno 5 -> pos 4 (fora)
    con.executescript("""
        INSERT INTO vw_ultimas_tentativas VALUES
            (1, 1, 'A1', 'ativo', 2022, 1, 'CC', 1, 'D1', 3, '2023.1', 4046, 9.0, 90.0, 1, 0),
            (2, 1, 'A1', 'ativo', 2022, 1, 'CC', 2, 'D2', 3, '2023.1', 4046, 9.0, 90.0, 1, 0),
            (3, 2, 'A2', 'concluido', 2021, 1, 'CC', 1, 'D1', 3, '2023.1', 4046, 9.0, 90.0, 1, 0),
            (4, 2, 'A2', 'concluido', 2021, 1, 'CC', 2, 'D2', 3, '2023.1', 4046, 9.0, 90.0, 1, 0),
            (5, 3, 'A3', 'ativo', 2023, 1, 'CC', 1, 'D1', 3, '2023.1', 4046, 8.5, 90.0, 1, 0),
            (6, 3, 'A3', 'ativo', 2023, 1, 'CC', 2, 'D2', 3, '2023.1', 4046, 8.5, 90.0, 1, 0),
            (7, 4, 'A4', 'ativo', 2023, 1, 'CC', 1, 'D1', 3, '2023.1', 4046, 8.0, 85.0, 1, 0),
            (8, 4, 'A4', 'ativo', 2023, 1, 'CC', 2, 'D2', 3, '2023.1', 4046, 8.0, 85.0, 1, 0),
            (9, 5, 'A5', 'ativo', 2023, 1, 'CC', 1, 'D1', 3, '2023.1', 4046, 7.0, 85.0, 1, 0),
            (10, 5, 'A5', 'ativo', 2023, 1, 'CC', 2, 'D2', 3, '2023.1', 4046, 7.0, 85.0, 1, 0);
    """)
    con.executescript(_ler_sql("02_metricas_academicas.sql"))
    con.executescript(_ler_sql("02_metricas_academicas.sql"))
    rows = con.execute("SELECT aluno_id, posicao FROM vw_alunos_destaque ORDER BY posicao, aluno_id").fetchall()
    assert rows == [(1, 1), (2, 1), (3, 2), (4, 3)]


def test_etapa2_vw_disciplinas_gargalo_sem_fanout_reincidencia_e_desempate():
    con = sqlite3.connect(":memory:")
    con.executescript("""
        CREATE TABLE cursos (id INTEGER PRIMARY KEY, nome TEXT, area TEXT);
        CREATE TABLE alunos (id INTEGER PRIMARY KEY, nome TEXT, curso_id INTEGER, ano_ingresso INTEGER, status TEXT);
    """)
    _criar_mock_etapa1(con)
    con.executescript("""
        -- D10 (MAT1): 3 tentativas (aluno 1 reprova e passa; aluno 2 reprova) -> tent=3, dist=2, reind=1 (50%), reprov_tent=66.67%, reprov_final=50.0%
        -- indice_gargalo = round(0.5*50 + 0.3*66.67 + 0.2*50, 2) = 55.0
        INSERT INTO vw_matriculas_enriquecidas VALUES
            (1, 1, 'A1', 'ativo', 2022, 1, 'CC', 'Exatas', 10, 'MAT1', 4, '2022.1', 2022, 4044, 4.0, 90.0, 'reprovado', 1, 0, 0, 0),
            (2, 1, 'A1', 'ativo', 2022, 1, 'CC', 'Exatas', 10, 'MAT1', 4, '2022.2', 2022, 4045, 7.0, 90.0, 'aprovado', 1, 1, 0, 0),
            (3, 2, 'A2', 'ativo', 2022, 1, 'CC', 'Exatas', 10, 'MAT1', 4, '2022.1', 2022, 4044, 8.0, 60.0, 'aprovado', 1, 0, 1, 0),
            -- trancado nao entra em tentativas finalizadas
            (4, 3, 'A3', 'ativo', 2022, 1, 'CC', 'Exatas', 10, 'MAT1', 4, '2022.2', 2022, 4045, NULL, 90.0, 'trancado', 0, 0, 0, 1),
            -- D11 (ALG1): 2 tentativas de 2 alunos distintos, ambos reprovam -> reprov_tent=100, reprov_final=100, reind=0 -> indice=80.0
            (5, 1, 'A1', 'ativo', 2022, 1, 'CC', 'Exatas', 11, 'ALG1', 4, '2022.1', 2022, 4044, 3.0, 80.0, 'reprovado', 1, 0, 0, 0),
            (6, 2, 'A2', 'ativo', 2022, 1, 'CC', 'Exatas', 11, 'ALG1', 4, '2022.1', 2022, 4044, 4.0, 80.0, 'reprovado', 1, 0, 0, 0),
            -- D12 (FIS1): empata com ALG1 em tudo exceto codigo ('ALG1' < 'FIS1')
            (7, 1, 'A1', 'ativo', 2022, 1, 'CC', 'Exatas', 12, 'FIS1', 4, '2022.1', 2022, 4044, 3.0, 80.0, 'reprovado', 1, 0, 0, 0),
            (8, 2, 'A2', 'ativo', 2022, 1, 'CC', 'Exatas', 12, 'FIS1', 4, '2022.1', 2022, 4044, 4.0, 80.0, 'reprovado', 1, 0, 0, 0),
            -- D13 (SO1): apenas 1 finalizada -> deve ficar FORA da view
            (9, 1, 'A1', 'ativo', 2022, 1, 'CC', 'Exatas', 13, 'SO1', 4, '2022.1', 2022, 4044, 2.0, 80.0, 'reprovado', 1, 0, 0, 0);
        INSERT INTO vw_ultimas_tentativas VALUES
            (2, 1, 'A1', 'ativo', 2022, 1, 'CC', 10, 'MAT1', 4, '2022.2', 4045, 7.0, 90.0, 1, 0),
            (3, 2, 'A2', 'ativo', 2022, 1, 'CC', 10, 'MAT1', 4, '2022.1', 4044, 8.0, 60.0, 0, 1),
            (5, 1, 'A1', 'ativo', 2022, 1, 'CC', 11, 'ALG1', 4, '2022.1', 4044, 3.0, 80.0, 0, 0),
            (6, 2, 'A2', 'ativo', 2022, 1, 'CC', 11, 'ALG1', 4, '2022.1', 4044, 4.0, 80.0, 0, 0),
            (7, 1, 'A1', 'ativo', 2022, 1, 'CC', 12, 'FIS1', 4, '2022.1', 4044, 3.0, 80.0, 0, 0),
            (8, 2, 'A2', 'ativo', 2022, 1, 'CC', 12, 'FIS1', 4, '2022.1', 4044, 4.0, 80.0, 0, 0),
            (9, 1, 'A1', 'ativo', 2022, 1, 'CC', 13, 'SO1', 4, '2022.1', 4044, 2.0, 80.0, 0, 0);
    """)
    con.executescript(_ler_sql("02_metricas_academicas.sql"))
    cur = con.execute("SELECT * FROM vw_disciplinas_gargalo ORDER BY pos_gargalo, disciplina_codigo")
    cols = [d[0] for d in cur.description]
    rows = cur.fetchall()
    assert cols == [
        "curso_id", "disciplina_id", "disciplina_codigo", "creditos",
        "tentativas_finalizadas", "alunos_distintos", "alunos_reincidentes",
        "taxa_reprovacao_tentativas_pct", "taxa_reprovacao_final_pct", "taxa_reincidencia_pct",
        "indice_gargalo", "pos_gargalo",
    ]
    assert rows == [
        (1, 11, "ALG1", 4, 2, 2, 0, 100.0, 100.0, 0.0, 80.0, 1),
        (1, 12, "FIS1", 4, 2, 2, 0, 100.0, 100.0, 0.0, 80.0, 2),
        (1, 10, "MAT1", 4, 3, 2, 1, 66.67, 50.0, 50.0, 55.0, 3),
    ]


# =============================================================================
# ETAPA 3 — 03_evolucao_e_coortes.sql (3 testes isolados com views fixas)
# =============================================================================


def test_etapa3_vw_evolucao_semestral_lacuna_media_movel_e_tendencia():
    con = sqlite3.connect(":memory:")
    con.executescript("""
        CREATE TABLE cursos (id INTEGER PRIMARY KEY, nome TEXT, area TEXT);
        CREATE TABLE alunos (id INTEGER PRIMARY KEY, nome TEXT, curso_id INTEGER, ano_ingresso INTEGER, status TEXT);
    """)
    _criar_mock_etapa1(con)
    # Semestres: 2022.1 (4044, 6.0), 2022.2 (4045, 6.5 -> melhora +0.5), 2023.1 (4046, 6.0 -> queda -0.5, mm3=6.17),
    # lacuna -> 2024.1 (4048, 6.3 -> estavel +0.3, acum=6.2, mm3=NULL), 2024.2 (4049, 6.8 -> melhora, mm3=NULL), 2025.1 (4050, 7.0 -> estavel, mm3=6.7)
    con.executescript("""
        INSERT INTO vw_matriculas_enriquecidas VALUES
            (1, 1, 'Ana', 'ativo', 2022, 1, 'CC', 'Exatas', 1, 'D1', 4, '2022.1', 2022, 4044, 6.0, 90.0, 'aprovado', 1, 1, 0, 0),
            (2, 1, 'Ana', 'ativo', 2022, 1, 'CC', 'Exatas', 2, 'D2', 4, '2022.2', 2022, 4045, 6.5, 90.0, 'aprovado', 1, 1, 0, 0),
            (3, 1, 'Ana', 'ativo', 2022, 1, 'CC', 'Exatas', 3, 'D3', 4, '2023.1', 2023, 4046, 6.0, 90.0, 'aprovado', 1, 1, 0, 0),
            (4, 1, 'Ana', 'ativo', 2022, 1, 'CC', 'Exatas', 4, 'D4', 4, '2024.1', 2024, 4048, 6.3, 90.0, 'aprovado', 1, 1, 0, 0),
            (5, 1, 'Ana', 'ativo', 2022, 1, 'CC', 'Exatas', 5, 'D5', 4, '2024.2', 2024, 4049, 6.8, 90.0, 'aprovado', 1, 1, 0, 0),
            (6, 1, 'Ana', 'ativo', 2022, 1, 'CC', 'Exatas', 6, 'D6', 4, '2025.1', 2025, 4050, 7.0, 90.0, 'aprovado', 1, 1, 0, 0);
    """)
    con.executescript(_ler_sql("03_evolucao_e_coortes.sql"))
    rows = con.execute(
        "SELECT semestre, semestres_desde_anterior, variacao, media_acumulada, media_movel_3, tendencia FROM vw_evolucao_semestral ORDER BY sem_idx"
    ).fetchall()
    assert rows == [
        ("2022.1", None, None, 6.0, None, "inicial"),
        ("2022.2", 1, 0.5, 6.25, None, "melhora"),
        ("2023.1", 1, -0.5, 6.17, 6.17, "queda"),
        ("2024.1", 2, 0.3, 6.2, None, "estavel"),
        ("2024.2", 1, 0.5, 6.32, None, "melhora"),
        ("2025.1", 1, 0.2, 6.43, 6.7, "estavel"),
    ]


def test_etapa3_vw_evolucao_semestral_sequencia_quedas_com_lacuna_e_reset():
    con = sqlite3.connect(":memory:")
    con.executescript("""
        CREATE TABLE cursos (id INTEGER PRIMARY KEY, nome TEXT, area TEXT);
        CREATE TABLE alunos (id INTEGER PRIMARY KEY, nome TEXT, curso_id INTEGER, ano_ingresso INTEGER, status TEXT);
    """)
    _criar_mock_etapa1(con)
    con.executescript("""
        INSERT INTO vw_matriculas_enriquecidas VALUES
            -- Aluno 1: 9.0 (inicial,0), 8.0 (queda,1), 7.0 (queda,2), 6.0 (queda,3), lacuna -> 5.0 (queda,1!), 4.0 (queda,2), 4.0 (estavel,0), 3.0 (queda,1)
            (1, 1, 'Ana', 'ativo', 2021, 1, 'CC', 'Exatas', 1, 'D1', 4, '2021.1', 2021, 4042, 9.0, 90.0, 'aprovado', 1, 1, 0, 0),
            (2, 1, 'Ana', 'ativo', 2021, 1, 'CC', 'Exatas', 2, 'D2', 4, '2021.2', 2021, 4043, 8.0, 90.0, 'aprovado', 1, 1, 0, 0),
            (3, 1, 'Ana', 'ativo', 2021, 1, 'CC', 'Exatas', 3, 'D3', 4, '2022.1', 2022, 4044, 7.0, 90.0, 'aprovado', 1, 1, 0, 0),
            (4, 1, 'Ana', 'ativo', 2021, 1, 'CC', 'Exatas', 4, 'D4', 4, '2022.2', 2022, 4045, 6.0, 90.0, 'aprovado', 1, 1, 0, 0),
            (5, 1, 'Ana', 'ativo', 2021, 1, 'CC', 'Exatas', 5, 'D5', 4, '2023.2', 2023, 4047, 5.0, 90.0, 'aprovado', 1, 1, 0, 0),
            (6, 1, 'Ana', 'ativo', 2021, 1, 'CC', 'Exatas', 6, 'D6', 4, '2024.1', 2024, 4048, 4.0, 90.0, 'reprovado', 1, 0, 0, 0),
            (7, 1, 'Ana', 'ativo', 2021, 1, 'CC', 'Exatas', 7, 'D7', 4, '2024.2', 2024, 4049, 4.0, 90.0, 'reprovado', 1, 0, 0, 0),
            (8, 1, 'Ana', 'ativo', 2021, 1, 'CC', 'Exatas', 8, 'D8', 4, '2025.1', 2025, 4050, 3.0, 90.0, 'reprovado', 1, 0, 0, 0),
            -- Aluno 2: particionamento independente (8.0 -> 7.0 -> 6.0)
            (9, 2, 'Bia', 'ativo', 2022, 1, 'CC', 'Exatas', 1, 'D1', 4, '2022.1', 2022, 4044, 8.0, 90.0, 'aprovado', 1, 1, 0, 0),
            (10, 2, 'Bia', 'ativo', 2022, 1, 'CC', 'Exatas', 2, 'D2', 4, '2022.2', 2022, 4045, 7.0, 90.0, 'aprovado', 1, 1, 0, 0),
            (11, 2, 'Bia', 'ativo', 2022, 1, 'CC', 'Exatas', 3, 'D3', 4, '2023.1', 2023, 4046, 6.0, 90.0, 'aprovado', 1, 1, 0, 0);
    """)
    con.executescript(_ler_sql("03_evolucao_e_coortes.sql"))
    rows = con.execute(
        "SELECT aluno_id, semestre, tendencia, sequencia_quedas FROM vw_evolucao_semestral ORDER BY aluno_id, sem_idx"
    ).fetchall()
    assert rows == [
        (1, "2021.1", "inicial", 0),
        (1, "2021.2", "queda", 1),
        (1, "2022.1", "queda", 2),
        (1, "2022.2", "queda", 3),
        (1, "2023.2", "queda", 1),
        (1, "2024.1", "queda", 2),
        (1, "2024.2", "estavel", 0),
        (1, "2025.1", "queda", 1),
        (2, "2022.1", "inicial", 0),
        (2, "2022.2", "queda", 1),
        (2, "2023.1", "queda", 2),
    ]


def test_etapa3_vw_evasao_coortes_exclui_transferidos_e_conta_precoce():
    con = sqlite3.connect(":memory:")
    con.executescript("""
        CREATE TABLE cursos (id INTEGER PRIMARY KEY, nome TEXT, area TEXT);
        CREATE TABLE alunos (id INTEGER PRIMARY KEY, nome TEXT, curso_id INTEGER, ano_ingresso INTEGER, status TEXT);
    """)
    _criar_mock_etapa1(con)
    con.executescript("""
        INSERT INTO cursos VALUES (1, '  Biologia ', 'Vida');
        INSERT INTO alunos VALUES
            (1, 'E1', 1, 2022, 'evadido'),      -- sem matriculas -> sem_aprovacao=1, precoce=1
            (2, 'E2', 1, 2022, 'evadido'),      -- finalizada em 2022.1 (aprov) + trancada em 2023.1 -> sem_aprovacao=0, precoce=1
            (3, 'E3', 1, 2022, 'evadido'),      -- finalizada em 2023.1 (reprov) -> sem_aprovacao=1, precoce=0
            (4, 'A1', 1, 2022, 'ativo'),
            (5, 'T1', 1, 2022, 'transferido');  -- excluido
        INSERT INTO vw_matriculas_enriquecidas VALUES
            (1, 2, 'E2', 'evadido', 2022, 1, 'Biologia', 'Vida', 1, 'B1', 4, '2022.1', 2022, 4044, 8.0, 90.0, 'aprovado', 1, 1, 0, 0),
            (2, 2, 'E2', 'evadido', 2022, 1, 'Biologia', 'Vida', 2, 'B2', 4, '2023.1', 2023, 4046, NULL, 80.0, 'trancado', 0, 0, 0, 1),
            (3, 3, 'E3', 'evadido', 2022, 1, 'Biologia', 'Vida', 1, 'B1', 4, '2023.1', 2023, 4046, 3.0, 80.0, 'reprovado', 1, 0, 0, 0);
    """)
    con.executescript(_ler_sql("03_evolucao_e_coortes.sql"))
    rows = con.execute("SELECT * FROM vw_evasao_coortes").fetchall()
    assert rows == [(1, "Biologia", 2022, 4, 3, 2, 2, 75.0, 75.0, 0.0, 0)]


def test_etapa3_vw_evasao_coortes_media_curso_delta_e_idempotencia():
    con = sqlite3.connect(":memory:")
    con.executescript("""
        CREATE TABLE cursos (id INTEGER PRIMARY KEY, nome TEXT, area TEXT);
        CREATE TABLE alunos (id INTEGER PRIMARY KEY, nome TEXT, curso_id INTEGER, ano_ingresso INTEGER, status TEXT);
    """)
    _criar_mock_etapa1(con)
    con.executescript("""
        INSERT INTO cursos VALUES (1, 'Historia', 'Humanas');
        INSERT INTO alunos VALUES
            (1, 'A', 1, 2021, 'evadido'), (2, 'B', 1, 2021, 'ativo'), (3, 'C', 1, 2021, 'ativo'), -- 33.33%
            (4, 'D', 1, 2022, 'evadido'), (5, 'E', 1, 2022, 'ativo'),                             -- 50.0%
            (6, 'F', 1, 2023, 'evadido'), (7, 'G', 1, 2023, 'evadido');                           -- 100.0%
    """)
    con.executescript(_ler_sql("03_evolucao_e_coortes.sql"))
    con.executescript(_ler_sql("03_evolucao_e_coortes.sql"))
    rows = con.execute(
        "SELECT ano_ingresso, taxa_evasao_pct, media_evasao_curso_pct, delta_curso_pp, acima_media_curso FROM vw_evasao_coortes ORDER BY ano_ingresso"
    ).fetchall()
    # media = round((33.33 + 50.0 + 100.0)/3, 2) = 61.11
    assert rows == [
        (2021, 33.33, 61.11, -27.78, 0),
        (2022, 50.0, 61.11, -11.11, 0),
        (2023, 100.0, 61.11, 38.89, 1),
    ]


# =============================================================================
# ETAPA 4 — 04_relatorio_executivo.sql (2 testes isolados com views fixas)
# =============================================================================


def _criar_mocks_etapas_2_e_3(con: sqlite3.Connection):
    con.executescript("""
        CREATE TABLE vw_desempenho_cursos (
            curso_id INTEGER, curso_nome TEXT, curso_area TEXT, total_alunos_ativos INTEGER,
            total_matriculas INTEGER, media_notas REAL, taxa_aprovacao_pct REAL,
            taxa_aprovacao_ponderada_pct REAL, taxa_reprovacao_falta_pct REAL, taxa_trancamento_pct REAL
        );
        CREATE TABLE vw_alunos_destaque (
            curso_id INTEGER, curso_nome TEXT, aluno_id INTEGER, aluno_nome TEXT, ano_ingresso INTEGER,
            cr REAL, creditos_aprovados INTEGER, taxa_aprovacao_aluno_pct REAL, media_frequencia REAL, posicao INTEGER
        );
        CREATE TABLE vw_disciplinas_gargalo (
            curso_id INTEGER, disciplina_id INTEGER, disciplina_codigo TEXT, creditos INTEGER,
            tentativas_finalizadas INTEGER, alunos_distintos INTEGER, alunos_reincidentes INTEGER,
            taxa_reprovacao_tentativas_pct REAL, taxa_reprovacao_final_pct REAL, taxa_reincidencia_pct REAL,
            indice_gargalo REAL, pos_gargalo INTEGER
        );
        CREATE TABLE vw_evolucao_semestral (
            aluno_id INTEGER, aluno_nome TEXT, curso_id INTEGER, semestre TEXT, sem_idx INTEGER,
            creditos_semestre INTEGER, media_semestre REAL, semestres_desde_anterior INTEGER,
            media_anterior REAL, variacao REAL, media_acumulada REAL, media_movel_3 REAL,
            tendencia TEXT, sequencia_quedas INTEGER
        );
        CREATE TABLE vw_evasao_coortes (
            curso_id INTEGER, curso_nome TEXT, ano_ingresso INTEGER, total_coorte INTEGER, evadidos INTEGER,
            evadidos_sem_aprovacao INTEGER, evadidos_precoce INTEGER, taxa_evasao_pct REAL,
            media_evasao_curso_pct REAL, delta_curso_pp REAL, acima_media_curso INTEGER
        );
    """)


def test_etapa4_relatorio_executivo_isolado_saude_alertas_ranking_e_ordenacao():
    con = sqlite3.connect(":memory:")
    _criar_mocks_etapas_2_e_3(con)
    con.executescript("""
        INSERT INTO vw_desempenho_cursos VALUES
            -- c1: saudavel (indice = 0.4*85 + 0.35*90 + 0.25*90 = 34+31.5+22.5 = 88.0)
            (1, 'Computacao', 'Exatas', 10, 20, 8.5, 90.0, 90.0, 5.0, 5.0),
            -- c2: critico por reprovacao_falta >= 30 (indice = 0.4*80 + 0.35*70 + 0.25*100 = 81.5)
            (2, 'Matematica', 'Exatas', 5, 10, 8.0, 70.0, 70.0, 30.0, 0.0),
            -- c3: atencao por alunos_em_queda > alunos_em_melhora (indice = 0.4*80 + 0.35*80 + 0.25*100 = 85.0)
            (3, 'Fisica', 'Exatas', 4, 8, 8.0, 80.0, 80.0, 0.0, 0.0),
            -- c4: sem_dados
            (4, 'Quimica', 'Exatas', 0, 0, NULL, 0.0, 0.0, 0.0, 0.0);
        INSERT INTO vw_evasao_coortes VALUES
            (1, 'Computacao', 2022, 10, 1, 1, 1, 10.0, 10.0, 0.0, 0);
        INSERT INTO vw_alunos_destaque VALUES
            (1, 'Computacao', 20, 'Zeca', 2022, 9.5, 12, 100.0, 95.0, 1),
            (1, 'Computacao', 10, 'Ana', 2021, 9.5, 12, 100.0, 95.0, 1);
        INSERT INTO vw_evolucao_semestral VALUES
            (30, 'AlunoQueda', 3, '2023.1', 4046, 4, 8.0, NULL, NULL, NULL, 8.0, NULL, 'inicial', 0),
            (30, 'AlunoQueda', 3, '2023.2', 4047, 4, 7.0, 1, 8.0, -1.0, 7.5, NULL, 'queda', 1);
    """)
    cols, rows = _rodar_select(con, "04_relatorio_executivo.sql")
    assert cols == [
        "curso_id", "curso_nome", "curso_area", "total_alunos_ativos", "media_notas",
        "taxa_aprovacao_ponderada_pct", "media_evasao_curso_pct", "coortes_acima_media",
        "total_evadidos_precoce", "pior_coorte_ano", "qtd_destaques", "melhor_cr",
        "lider_nome", "qtd_disciplinas_gargalo", "pior_disciplina_codigo",
        "alunos_em_queda", "alunos_em_melhora", "alunos_queda_recorrente",
        "indice_saude", "nivel_alerta", "ranking_area",
    ]
    # Ordem: critico (c2), atencao (c3), saudavel (c1), sem_dados (c4)
    assert [(r[0], r[18], r[19], r[20]) for r in rows] == [
        (2, 81.5, "critico", 3),
        (3, 85.0, "atencao", 2),
        (1, 88.0, "saudavel", 1),
        (4, None, "sem_dados", None),
    ]
    # Lider de c1: Ana (ano_ingresso 2021 < 2022)
    c1 = rows[2]
    assert c1[9] == 2022 and c1[10] == 2 and c1[11] == 9.5 and c1[12] == "Ana"


def test_etapa4_relatorio_executivo_desempate_pior_coorte_e_sem_evadidos():
    con = sqlite3.connect(":memory:")
    _criar_mocks_etapas_2_e_3(con)
    con.executescript("""
        INSERT INTO vw_desempenho_cursos VALUES
            (1, 'C1', 'A', 5, 10, 8.0, 80.0, 80.0, 0.0, 0.0),
            (2, 'C2', 'A', 5, 10, 8.0, 80.0, 80.0, 0.0, 0.0);
        INSERT INTO vw_evasao_coortes VALUES
            -- C1: duas coortes empatadas em taxa 50% e evadidos 2, mas 2022 tem mais evadidos_sem_aprovacao
            (1, 'C1', 2021, 4, 2, 1, 1, 50.0, 50.0, 0.0, 0),
            (1, 'C1', 2022, 4, 2, 2, 1, 50.0, 50.0, 0.0, 0),
            -- C2: coorte sem evadidos -> pior_coorte_ano deve ser NULL
            (2, 'C2', 2023, 5, 0, 0, 0, 0.0, 0.0, 0.0, 0);
    """)
    _, rows = _rodar_select(con, "04_relatorio_executivo.sql")
    por_id = {r[0]: r for r in rows}
    assert por_id[1][9] == 2022
    assert por_id[1][19] == "critico"  # media_evasao_curso_pct >= 40
    assert por_id[2][9] is None
    assert por_id[2][19] == "saudavel"


def test_etapa4_relatorio_executivo_gargalo_e_queda_recorrente_nos_alertas():
    con = sqlite3.connect(":memory:")
    _criar_mocks_etapas_2_e_3(con)
    con.executescript("""
        INSERT INTO vw_desempenho_cursos VALUES
            (1, 'C_Critico', 'Exatas', 10, 30, 8.5, 90.0, 90.0, 0.0, 0.0),
            (2, 'C_Atencao', 'Exatas', 10, 30, 8.5, 90.0, 90.0, 0.0, 0.0),
            (3, 'C_Saudavel', 'Exatas', 10, 30, 8.5, 90.0, 90.0, 0.0, 0.0);
        INSERT INTO vw_disciplinas_gargalo VALUES
            -- C2 tem 1 disciplina com indice_gargalo = 40.0 -> gera atencao
            (2, 10, 'MAT2', 4, 5, 4, 1, 40.0, 46.0, 25.0, 40.0, 1),
            (2, 11, 'ALG1', 4, 5, 4, 0, 20.0, 20.0, 0.0, 16.0, 2),
            -- C3 tem disciplina abaixo de 40.0 -> pior_disciplina_codigo preenchido, mas qtd=0 -> saudavel
            (3, 12, 'BD1', 4, 4, 3, 1, 25.0, 0.0, 33.33, 14.17, 1);
        INSERT INTO vw_evolucao_semestral VALUES
            -- C1: dois alunos com sequencia_quedas >= 2 no ULTIMO semestre -> critico!
            (1, 'A1', 1, '2023.1', 4046, 4, 7.0, 1, 8.0, -1.0, 7.5, NULL, 'queda', 1),
            (1, 'A1', 1, '2023.2', 4047, 4, 6.0, 1, 7.0, -1.0, 7.0, 7.0, 'queda', 2),
            (2, 'A2', 1, '2023.2', 4047, 4, 6.0, 1, 7.0, -1.0, 7.0, 7.0, 'queda', 3),
            -- C3: aluno teve sequencia_quedas=2 no PENULTIMO semestre, mas recuperou no ULTIMO -> nao conta!
            (3, 'A3', 3, '2023.1', 4046, 4, 6.0, 1, 7.0, -1.0, 7.0, 7.0, 'queda', 2),
            (3, 'A3', 3, '2023.2', 4047, 4, 8.0, 1, 6.0, 2.0, 7.25, 7.0, 'melhora', 0);
    """)
    _, rows = _rodar_select(con, "04_relatorio_executivo.sql")
    por_id = {r[0]: r for r in rows}
    assert por_id[1][17] == 2 and por_id[1][19] == "critico"
    assert por_id[2][13] == 1 and por_id[2][14] == "MAT2" and por_id[2][19] == "atencao"
    assert por_id[3][13] == 0 and por_id[3][14] == "BD1" and por_id[3][17] == 0 and por_id[3][19] == "saudavel"


# =============================================================================
# INTEGRAÇÃO — Pipeline completo 01 -> 02 -> 03 -> 04 (11 testes)
# =============================================================================


def test_integracao_banco_vazio():
    con = _novo_banco()
    cols, rows = _rodar_pipeline(con)
    assert len(cols) == 21
    assert rows == []


def test_integracao_dados_exemplo_executa_sem_erro_e_mantem_invariantes():
    con = _novo_banco()
    con.executescript(_ler_sql("dados_exemplo.sql"))
    cols, rows = _rodar_pipeline(con)
    assert len(cols) == 21
    n_cursos = con.execute("SELECT COUNT(*) FROM cursos").fetchone()[0]
    assert len(rows) == n_cursos
    for r in rows:
        assert r[19] in ("critico", "atencao", "saudavel", "sem_dados")
        if r[4] is None:
            assert r[18] is None and r[19] == "sem_dados" and r[20] is None
        else:
            assert r[18] is not None and r[20] >= 1


def test_integracao_fluxo_completo_multiplos_cursos_e_areas():
    con = _novo_banco()
    con.executescript("""
        INSERT INTO cursos VALUES (1, '  Computacao ', ' Exatas '), (2, '  Letras ', ' Humanas ');
        INSERT INTO alunos VALUES
            (1, '  Ana  ', 1, 2022, 'ativo'),
            (2, 'Bruno', 1, 2022, 'ativo'),
            (3, 'Carla', 2, 2022, 'evadido'),
            (4, 'Diego', 2, 2022, 'ativo');
        INSERT INTO disciplinas VALUES (1, ' d1 ', 'D1', 4), (2, 'd2', 'D2', 4);
        INSERT INTO matriculas VALUES
            (1, 1, 1, ' 2022.1 ', 9.0, 95.0, 'aprovado'),
            (2, 1, 2, '2022.2', 9.5, 95.0, 'aprovado'),
            (3, 2, 1, '2022.1', 8.0, 80.0, 'aprovado'),
            (4, 2, 2, '2022.2', 8.5, 85.0, 'aprovado'),
            (5, 3, 1, '2022.1', 3.0, 50.0, 'reprovado'),
            (6, 4, 1, '2022.1', 6.0, 80.0, 'aprovado');
    """)
    _, rows = _rodar_pipeline(con)
    # Letras (curso 2): media_evasao=50% >= 40% -> critico, ranking_area=1 (unica de Humanas), gargalo D1 (indice 40.0)
    # Computacao (curso 1): saudavel, ranking_area=1 (unica de Exatas), lider='Ana'
    assert rows[0][0] == 2 and rows[0][13] == 1 and rows[0][14] == "D1" and rows[0][19] == "critico" and rows[0][20] == 1 and rows[0][9] == 2022
    assert rows[1][0] == 1 and rows[1][13] == 0 and rows[1][19] == "saudavel" and rows[1][20] == 1 and rows[1][12] == "Ana"
    assert rows[1][16] == 2  # Ana e Bruno ambos em melhora (+0.5)


def test_integracao_curso_somente_trancamentos_fica_sem_dados():
    con = _novo_banco()
    con.executescript("""
        INSERT INTO cursos VALUES (1, 'Artes', 'Humanas');
        INSERT INTO alunos VALUES (1, 'Lia', 1, 2024, 'ativo');
        INSERT INTO disciplinas VALUES (1, 'AR1', 'Desenho', 4);
        INSERT INTO matriculas VALUES (1, 1, 1, '2024.1', 9.0, 100.0, 'trancado');
    """)
    _, rows = _rodar_pipeline(con)
    assert len(rows) == 1
    assert rows[0][4] is None and rows[0][18] is None and rows[0][19] == "sem_dados" and rows[0][20] is None


def test_integracao_reexecucao_idempotente_de_todas_camadas():
    con = _novo_banco()
    con.executescript(_ler_sql("dados_exemplo.sql"))
    _, r1 = _rodar_pipeline(con)
    _, r2 = _rodar_pipeline(con)
    assert r1 == r2


def test_integracao_frequencia_75_propaga_para_alerta_critico():
    con = _novo_banco()
    con.executescript("""
        INSERT INTO cursos VALUES (1, 'Eng', 'Exatas');
        INSERT INTO alunos VALUES (1, 'Joao', 1, 2023, 'ativo');
        INSERT INTO disciplinas VALUES (1, 'M1', 'M1', 4), (2, 'M2', 'M2', 4), (3, 'M3', 'M3', 4);
        INSERT INTO matriculas VALUES
            (1, 1, 1, '2023.1', 9.0, 74.9, 'aprovado'), -- reprovacao por falta!
            (2, 1, 2, '2023.1', 9.0, 75.0, 'aprovado'),
            (3, 1, 3, '2023.1', 9.0, 80.0, 'aprovado');
    """)
    _, rows = _rodar_pipeline(con)
    # 1/3 = 33.33% reprovacao por falta >= 30% -> critico, mesmo com media 9.0
    assert rows[0][5] == 66.67
    assert rows[0][19] == "critico"


def test_integracao_retentativa_e_trancamento_propagam_para_lider():
    con = _novo_banco()
    con.executescript("""
        INSERT INTO cursos VALUES (1, 'Med', 'Saude');
        INSERT INTO alunos VALUES (1, 'Clara', 1, 2022, 'ativo'), (2, 'Pedro', 1, 2022, 'ativo');
        INSERT INTO disciplinas VALUES (1, 'AN1', 'Anatomia', 4), (2, 'FI1', 'Fisiologia', 4);
        INSERT INTO matriculas VALUES
            -- Clara reprova AN1 em 2022.1, depois tira 10.0 em 2022.2 e tranca em 2023.1
            (1, 1, 1, '2022.1', 2.0, 90.0, 'reprovado'),
            (2, 1, 1, '2022.2', 10.0, 90.0, 'aprovado'),
            (3, 1, 1, '2023.1', 1.0, 90.0, 'trancado'),
            (4, 1, 2, '2022.2', 9.0, 90.0, 'aprovado'),
            -- Pedro tem CR 8.5
            (5, 2, 1, '2022.1', 8.5, 90.0, 'aprovado'),
            (6, 2, 2, '2022.2', 8.5, 90.0, 'aprovado');
    """)
    _, rows = _rodar_pipeline(con)
    # Ultimas tentativas de Clara: 10.0 e 9.0 -> CR = 9.5 -> lider
    assert rows[0][10] == 2 and rows[0][11] == 9.5 and rows[0][12] == "Clara"


def test_integracao_transferido_excluido_e_evasao_precoce_com_trancado():
    con = _novo_banco()
    con.executescript("""
        INSERT INTO cursos VALUES (1, 'Eco', 'Sociais');
        INSERT INTO alunos VALUES
            (1, 'T', 1, 2022, 'transferido'),
            (2, 'E', 1, 2022, 'evadido'),
            (3, 'A', 1, 2022, 'ativo'),
            (4, 'B', 1, 2022, 'ativo');
        INSERT INTO disciplinas VALUES (1, 'E1', 'Micro', 4);
        INSERT INTO matriculas VALUES
            (1, 2, 1, '2022.1', 4.0, 80.0, 'reprovado'),
            (2, 2, 1, '2023.1', NULL, 80.0, 'trancado'),
            (3, 3, 1, '2022.1', 8.0, 90.0, 'aprovado'),
            (4, 4, 1, '2022.1', 8.0, 90.0, 'aprovado');
    """)
    _, rows = _rodar_pipeline(con)
    # 1 evadido de 3 nao-transferidos = 33.33%; precoce = 1
    assert rows[0][6] == 33.33 and rows[0][8] == 1 and rows[0][9] == 2022


def test_integracao_queda_no_ultimo_semestre_gera_atencao():
    con = _novo_banco()
    con.executescript("""
        INSERT INTO cursos VALUES (1, 'Adm', 'Sociais');
        INSERT INTO alunos VALUES (1, 'Eva', 1, 2022, 'ativo');
        INSERT INTO disciplinas VALUES (1, 'A1', 'A1', 4), (2, 'A2', 'A2', 4), (3, 'A3', 'A3', 4);
        INSERT INTO matriculas VALUES
            (1, 1, 1, '2022.1', 8.0, 95.0, 'aprovado'),
            (2, 1, 2, '2022.2', 9.5, 95.0, 'aprovado'), -- melhora intermediaria
            (3, 1, 3, '2024.1', 8.5, 95.0, 'aprovado'); -- queda no ultimo semestre (com lacuna)
    """)
    _, rows = _rodar_pipeline(con)
    # Ultimo semestre de Eva e queda -> alunos_em_queda=1, alunos_em_melhora=0 -> atencao (apesar de indice_saude alto)
    assert rows[0][15] == 1 and rows[0][16] == 0 and rows[0][17] == 0 and rows[0][19] == "atencao"


def test_integracao_trancamento_20_pct_gera_atencao_e_desempate_ranking_area():
    con = _novo_banco()
    con.executescript("""
        INSERT INTO cursos VALUES (1, 'C1', 'Exatas'), (2, 'C2', 'Exatas');
        INSERT INTO alunos VALUES (1, 'A1', 1, 2023, 'ativo'), (2, 'A2', 2, 2023, 'ativo');
        INSERT INTO disciplinas VALUES (1, 'D1', 'D1', 4), (2, 'D2', 'D2', 4), (3, 'D3', 'D3', 4), (4, 'D4', 'D4', 4), (5, 'D5', 'D5', 4);
        INSERT INTO matriculas VALUES
            -- C1: 4 aprovadas nota 8.0 + 1 trancada (20%) -> indice 92.0, atencao
            (1, 1, 1, '2023.1', 8.0, 90.0, 'aprovado'),
            (2, 1, 2, '2023.1', 8.0, 90.0, 'aprovado'),
            (3, 1, 3, '2023.1', 8.0, 90.0, 'aprovado'),
            (4, 1, 4, '2023.1', 8.0, 90.0, 'aprovado'),
            (5, 1, 5, '2023.1', NULL, 90.0, 'trancado'),
            -- C2: 4 aprovadas nota 8.0, 0 trancadas -> indice 92.0, saudavel
            (6, 2, 1, '2023.1', 8.0, 90.0, 'aprovado'),
            (7, 2, 2, '2023.1', 8.0, 90.0, 'aprovado'),
            (8, 2, 3, '2023.1', 8.0, 90.0, 'aprovado'),
            (9, 2, 4, '2023.1', 8.0, 90.0, 'aprovado');
    """)
    _, rows = _rodar_pipeline(con)
    # C1 e atencao (vem primeiro na ordenacao), C2 e saudavel; ambos empatam em ranking_area = 1
    assert rows[0][0] == 1 and rows[0][19] == "atencao" and rows[0][20] == 1
    assert rows[1][0] == 2 and rows[1][19] == "saudavel" and rows[1][20] == 1


def _medir_relatorio(n_alunos):
    n_matriculas = 10 * n_alunos
    rng = random.Random(2026)
    con = _novo_banco()
    con.executemany("INSERT INTO cursos VALUES (?, ?, ?)", [(i, f"Curso {i}", f"Area {i % 3}") for i in range(1, 11)])
    con.executemany("INSERT INTO disciplinas VALUES (?, ?, ?, ?)", [(i, f"D{i:02d}", f"Disc {i}", (i % 3) * 2 + 2) for i in range(1, 21)])
    alunos = [(i, f"Aluno {i}", (i % 10) + 1, 2021 + (i % 4), rng.choice(["ativo", "ativo", "concluido", "evadido", "transferido"])) for i in range(1, n_alunos + 1)]
    con.executemany("INSERT INTO alunos VALUES (?, ?, ?, ?, ?)", alunos)
    semestres = ["2021.1", "2021.2", "2022.1", "2022.2", "2023.1", "2023.2", "2024.1", "2024.2"]
    mats = [
        (i, (i % n_alunos) + 1, (i % 20) + 1, rng.choice(semestres), round(rng.uniform(2.0, 10.0), 1), round(rng.uniform(60.0, 100.0), 1), rng.choice(["aprovado", "aprovado", "reprovado", "trancado"]))
        for i in range(1, n_matriculas + 1)
    ]
    con.executemany("INSERT INTO matriculas VALUES (?, ?, ?, ?, ?, ?, ?)", mats)

    operacoes = 0

    def contar():
        nonlocal operacoes
        operacoes += 1000
        return int(operacoes >= 30_000_000)

    con.set_progress_handler(contar, 1000)
    try:
        _, rows = _rodar_pipeline(con)
    finally:
        con.set_progress_handler(None, 0)
        con.close()
    assert len(rows) == 10
    assert all(r[18] is not None for r in rows)
    return operacoes


def test_integracao_escala_6000_matriculas_sem_correlacao_quadratica():
    pequena = _medir_relatorio(200)
    grande = _medir_relatorio(600)
    assert grande <= 6 * pequena + 20_000, (pequena, grande)


def test_integracao_disciplina_gargalo_reincidencia_propaga_para_atencao():
    con = _novo_banco()
    con.executescript("""
        INSERT INTO cursos VALUES (1, 'Eng Comp', 'Exatas');
        INSERT INTO alunos VALUES (1, 'A1', 1, 2022, 'ativo'), (2, 'A2', 1, 2022, 'ativo');
        INSERT INTO disciplinas VALUES (1, ' cal1 ', 'Calculo 1', 4), (2, 'prog1', 'Prog 1', 8), (3, 'prog2', 'Prog 2', 8);
        INSERT INTO matriculas VALUES
            -- CAL1: A1 reprova e passa (reincidente), A2 reprova -> reprov_tent=66.67%, reprov_final=50%, reinc=50% -> indice=55.0 >= 40
            (1, 1, 1, '2022.1', 4.0, 90.0, 'reprovado'),
            (2, 1, 1, '2022.2', 8.0, 90.0, 'aprovado'),
            (3, 2, 1, '2022.1', 4.0, 90.0, 'reprovado'),
            -- Outras disciplinas com notas altas para manter indice_saude > 75 e alunos em melhora
            (4, 1, 2, '2022.1', 9.0, 95.0, 'aprovado'),
            (5, 1, 3, '2022.2', 10.0, 95.0, 'aprovado'),
            (6, 2, 2, '2022.1', 9.0, 95.0, 'aprovado'),
            (7, 2, 3, '2022.2', 10.0, 95.0, 'aprovado');
    """)
    _, rows = _rodar_pipeline(con)
    assert rows[0][13] == 1 and rows[0][14] == "CAL1" and rows[0][18] >= 75.0 and rows[0][19] == "atencao"


def test_integracao_queda_recorrente_consecutiva_vs_lacuna_propaga_para_critico():
    con = _novo_banco()
    con.executescript("""
        INSERT INTO cursos VALUES (1, 'Curso Consecutivo', 'Exatas'), (2, 'Curso Com Lacuna', 'Exatas');
        INSERT INTO alunos VALUES
            (1, 'A1', 1, 2022, 'ativo'), (2, 'A2', 1, 2022, 'ativo'),
            (3, 'B1', 2, 2022, 'ativo'), (4, 'B2', 2, 2022, 'ativo');
        INSERT INTO disciplinas VALUES (1, 'D1', 'D1', 4), (2, 'D2', 'D2', 4), (3, 'D3', 'D3', 4);
        INSERT INTO matriculas VALUES
            -- Curso 1: 2 alunos com 2 quedas consecutivas sem lacuna (9 -> 8 -> 7) -> sequencia_quedas=2 -> critico!
            (1, 1, 1, '2022.1', 9.0, 95.0, 'aprovado'), (2, 1, 2, '2022.2', 8.0, 95.0, 'aprovado'), (3, 1, 3, '2023.1', 7.0, 95.0, 'aprovado'),
            (4, 2, 1, '2022.1', 9.0, 95.0, 'aprovado'), (5, 2, 2, '2022.2', 8.0, 95.0, 'aprovado'), (6, 2, 3, '2023.1', 7.0, 95.0, 'aprovado'),
            -- Curso 2: 2 alunos com 2 quedas MAS com lacuna entre 2022.2 e 2023.2 -> sequencia_quedas=1 -> atencao (nao critico)!
            (7, 3, 1, '2022.1', 9.0, 95.0, 'aprovado'), (8, 3, 2, '2022.2', 8.0, 95.0, 'aprovado'), (9, 3, 3, '2023.2', 7.0, 95.0, 'aprovado'),
            (10, 4, 1, '2022.1', 9.0, 95.0, 'aprovado'), (11, 4, 2, '2022.2', 8.0, 95.0, 'aprovado'), (12, 4, 3, '2023.2', 7.0, 95.0, 'aprovado');
    """)
    _, rows = _rodar_pipeline(con)
    por_id = {r[0]: r for r in rows}
    assert por_id[1][15] == 2 and por_id[1][17] == 2 and por_id[1][19] == "critico"
    assert por_id[2][15] == 2 and por_id[2][17] == 0 and por_id[2][19] == "atencao"


def test_integracao_retentativa_reduz_taxa_final_mas_mantem_reincidencia():
    con = _novo_banco()
    con.executescript("""
        INSERT INTO cursos VALUES (1, 'Sistemas', 'Exatas');
        INSERT INTO alunos VALUES (1, 'Ana', 1, 2022, 'ativo'), (2, 'Bia', 1, 2022, 'ativo');
        INSERT INTO disciplinas VALUES (1, ' ed1 ', 'Estruturas', 4), (2, 'bd1', 'Banco', 8);
        INSERT INTO matriculas VALUES
            -- ED1: Ana e Bia reprovam em 2022.1 e passam em 2022.2 -> reprov_final=0%, reprov_tent=50%, reinc=100% -> indice=35.0 (< 40.0)
            (1, 1, 1, '2022.1', 4.0, 90.0, 'reprovado'),
            (2, 1, 1, '2022.2', 8.5, 90.0, 'aprovado'),
            (3, 2, 1, '2022.1', 4.5, 90.0, 'reprovado'),
            (4, 2, 1, '2022.2', 9.0, 90.0, 'aprovado'),
            -- BD1: ambas passam com 9.5 para manter media e aprovacao altas
            (5, 1, 2, '2022.2', 9.5, 95.0, 'aprovado'),
            (6, 2, 2, '2022.2', 9.5, 95.0, 'aprovado');
    """)
    _, rows = _rodar_pipeline(con)
    garg = con.execute("SELECT disciplina_codigo, alunos_reincidentes, taxa_reprovacao_tentativas_pct, taxa_reprovacao_final_pct, taxa_reincidencia_pct, indice_gargalo FROM vw_disciplinas_gargalo WHERE disciplina_codigo = 'ED1'").fetchone()
    assert garg == ("ED1", 2, 50.0, 0.0, 100.0, 35.0)
    # indice_gargalo=35.0 < 40.0 -> qtd_disciplinas_gargalo=0, mas pior_disciplina_codigo='ED1'
    assert rows[0][13] == 0 and rows[0][14] == "ED1" and rows[0][19] == "saudavel"
