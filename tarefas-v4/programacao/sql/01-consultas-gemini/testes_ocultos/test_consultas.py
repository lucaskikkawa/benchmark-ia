from pathlib import Path
import sqlite3
import pytest

RAIZ = Path(__file__).resolve().parent.parent


def _criar_db(seed_sql: str = "") -> sqlite3.Connection:
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.executescript((RAIZ / "esquema.sql").read_text(encoding="utf-8"))
    if seed_sql:
        con.executescript(seed_sql)
    return con


def _rodar_sql(con: sqlite3.Connection, arquivo: str):
    path = RAIZ / arquivo
    assert path.is_file(), f"Arquivo {arquivo} não encontrado"
    cur = con.execute(path.read_text(encoding="utf-8"))
    cols = [d[0] for d in cur.description]
    rows = [dict(r) for r in cur.fetchall()]
    return cols, rows


SEED_COMPLETO = """
INSERT INTO cursos (id, nome, area) VALUES
  (1, 'Engenharia Ambiental', 'Exatas'),
  (2, 'Letras', 'Humanas'),
  (3, 'Biomedicina', 'Saúde');

INSERT INTO alunos (id, nome, curso_id, ano_ingresso, status) VALUES
  (1, 'Alice', 1, 2024, 'ativo'),
  (2, 'Bruno', 1, 2024, 'ativo'),
  (3, 'Carla', 1, 2024, 'evadido'),
  (4, 'Daniel', 1, 2024, 'transferido'),
  (5, 'Eva', 1, 2025, 'ativo'),
  (6, 'Fábio', 1, 2025, 'concluido'),
  (7, 'Gabi', 2, 2024, 'ativo'),
  (8, 'Hugo', 2, 2024, 'evadido'),
  (9, 'Iris', 2, 2024, 'evadido'),
  (10, 'João', 2, 2025, 'transferido');

INSERT INTO disciplinas (id, codigo, nome, creditos) VALUES
  (1, 'D1', 'Cálculo', 4),
  (2, 'D2', 'Estatística', 2),
  (3, 'D3', 'Ecologia', 6);

INSERT INTO matriculas (id, aluno_id, disciplina_id, semestre, nota, frequencia, status) VALUES
  -- Alice (curso 1): 2024.1 -> (8*4 + 5*2)/6 = 7.0; 2024.2 -> (10*6)/6 = 10.0; CR=(32+10+60)/12 = 8.5
  (1, 1, 1, '2024.1', 8.0, 90, 'aprovado'),
  (2, 1, 2, '2024.1', 5.0, 80, 'reprovado'),
  (3, 1, 3, '2024.2', 10.0, 95, 'aprovado'),
  (4, 1, 2, '2024.2', NULL, 50, 'trancado'),
  -- Bruno (curso 1): CR = (9*4 + 7.5*2)/6 = 51/6 = 8.5 (empata com Alice!)
  (5, 2, 1, '2024.1', 9.0, 90, 'aprovado'),
  (6, 2, 2, '2024.2', 7.5, 85, 'aprovado'),
  -- Carla (curso 1): 2 mats -> (6*4 + 6*2)/6 = 6.0 (posição 2!)
  (7, 3, 1, '2024.1', 6.0, 80, 'aprovado'),
  (8, 3, 2, '2024.1', 6.0, 80, 'aprovado'),
  -- Eva (curso 1): 2 mats -> 5.0 (posição 3!)
  (9, 5, 1, '2025.1', 5.0, 75, 'reprovado'),
  (10, 5, 2, '2025.1', 5.0, 75, 'reprovado'),
  -- Fábio (curso 1): 2 mats -> 4.0 (posição 4 -> fora do top 3!)
  (11, 6, 1, '2025.1', 4.0, 70, 'reprovado'),
  (12, 6, 2, '2025.1', 4.0, 70, 'reprovado'),
  -- Daniel (curso 1): apenas 1 matrícula finalizada -> fora de q2!
  (13, 4, 1, '2024.1', 10.0, 100, 'aprovado'),
  -- Gabi (curso 2): apenas trancada -> curso 2 tem 0 finalizadas!
  (14, 7, 1, '2024.1', NULL, 30, 'trancado');
"""


def test_q1_colunas_e_todos_cursos_inclusive_vazios():
    con = _criar_db(SEED_COMPLETO)
    cols, rows = _rodar_sql(con, "q1_desempenho_cursos.sql")
    assert cols == ["curso_id", "curso_nome", "total_alunos_ativos", "media_notas", "taxa_aprovacao_pct"]
    assert len(rows) == 3
    # Curso 1: 3 ativos (Alice, Bruno, Eva). Não pode inflar por fan-out das matrículas!
    assert rows[0]["curso_id"] == 1
    assert rows[0]["total_alunos_ativos"] == 3
    # Curso 2: 1 ativo (Gabi), 0 matrículas finalizadas -> media NULL, taxa 0.0
    assert rows[1] == {
        "curso_id": 2,
        "curso_nome": "Letras",
        "total_alunos_ativos": 1,
        "media_notas": None,
        "taxa_aprovacao_pct": 0.0,
    }
    # Curso 3: 0 alunos, 0 matrículas
    assert rows[2] == {
        "curso_id": 3,
        "curso_nome": "Biomedicina",
        "total_alunos_ativos": 0,
        "media_notas": None,
        "taxa_aprovacao_pct": 0.0,
    }


def test_q1_media_ponderada_e_taxa_aprovacao_curso1():
    con = _criar_db(SEED_COMPLETO)
    _, rows = _rodar_sql(con, "q1_desempenho_cursos.sql")
    # Curso 1 finalizadas (12 linhas):
    # Alice: 8*4+5*2+10*6 = 102 (cred 12), 2 aprov
    # Bruno: 9*4+7.5*2 = 51 (cred 6), 2 aprov
    # Carla: 6*4+6*2 = 36 (cred 6), 2 aprov
    # Eva: 5*4+5*2 = 30 (cred 6), 0 aprov
    # Fabio: 4*4+4*2 = 24 (cred 6), 0 aprov
    # Daniel: 10*4 = 40 (cred 4), 1 aprov
    # Total pond = 283, cred = 40 -> 7.075 -> 7.08; aprov = 7/12 = 58.33%
    assert rows[0]["media_notas"] == pytest.approx(7.08, abs=1e-6)
    assert rows[0]["taxa_aprovacao_pct"] == pytest.approx(58.33, abs=1e-6)


def test_q1_ignora_trancadas_mesmo_com_nota_nao_nula():
    seed = """
    INSERT INTO cursos VALUES (1, 'Física', 'Exatas');
    INSERT INTO alunos VALUES (1, 'A', 1, 2025, 'ativo');
    INSERT INTO disciplinas VALUES (1, 'F1', 'Mecânica', 4), (2, 'F2', 'Óptica', 4);
    INSERT INTO matriculas VALUES
      (1, 1, 1, '2025.1', 9.0, 95, 'aprovado'),
      (2, 1, 2, '2025.1', 2.0, 10, 'trancado');
    """
    con = _criar_db(seed)
    _, rows = _rodar_sql(con, "q1_desempenho_cursos.sql")
    assert rows[0]["media_notas"] == 9.0
    assert rows[0]["taxa_aprovacao_pct"] == 100.0


def test_q2_dense_rank_empates_e_minimo_duas_matriculas():
    con = _criar_db(SEED_COMPLETO)
    cols, rows = _rodar_sql(con, "q2_top_alunos_curso.sql")
    assert cols == ["curso_id", "curso_nome", "aluno_id", "aluno_nome", "cr", "posicao"]
    # Curso 1: Alice (8.5, pos 1), Bruno (8.5, pos 1), Carla (6.0, pos 2), Eva (5.0, pos 3).
    # Daniel (1 mat) excluído; Fábio (pos 4) excluído. Curso 2 sem finalizadas.
    assert [(r["aluno_nome"], r["cr"], r["posicao"]) for r in rows] == [
        ("Alice", 8.5, 1),
        ("Bruno", 8.5, 1),
        ("Carla", 6.0, 2),
        ("Eva", 5.0, 3),
    ]


def test_q2_multiplos_cursos_particionados_independentemente():
    seed = """
    INSERT INTO cursos VALUES (1, 'C1', 'A'), (2, 'C2', 'B');
    INSERT INTO alunos VALUES
      (1, 'A1', 1, 2024, 'ativo'), (2, 'A2', 1, 2024, 'ativo'),
      (3, 'B1', 2, 2024, 'ativo'), (4, 'B2', 2, 2024, 'ativo');
    INSERT INTO disciplinas VALUES (1, 'X1', 'X', 2), (2, 'X2', 'Y', 4);
    INSERT INTO matriculas VALUES
      (1, 1, 1, '2024.1', 6.0, 80, 'aprovado'), (2, 1, 2, '2024.1', 9.0, 80, 'aprovado'),
      (3, 2, 1, '2024.1', 7.0, 80, 'aprovado'), (4, 2, 2, '2024.1', 7.0, 80, 'aprovado'),
      (5, 3, 1, '2024.1', 5.0, 80, 'reprovado'), (6, 3, 2, '2024.1', 5.0, 80, 'reprovado'),
      (7, 4, 1, '2024.1', 10.0, 80, 'aprovado'), (8, 4, 2, '2024.1', 8.5, 80, 'aprovado');
    """
    con = _criar_db(seed)
    _, rows = _rodar_sql(con, "q2_top_alunos_curso.sql")
    assert [(r["curso_id"], r["aluno_nome"], r["cr"], r["posicao"]) for r in rows] == [
        (1, "A1", 8.0, 1),
        (1, "A2", 7.0, 2),
        (2, "B2", 9.0, 1),
        (2, "B1", 5.0, 2),
    ]


def test_q2_banco_sem_alunos_elegiveis_retorna_vazio():
    seed = """
    INSERT INTO cursos VALUES (1, 'C1', 'A');
    INSERT INTO alunos VALUES (1, 'A1', 1, 2024, 'ativo');
    INSERT INTO disciplinas VALUES (1, 'X1', 'X', 4);
    INSERT INTO matriculas VALUES (1, 1, 1, '2024.1', 9.0, 90, 'aprovado');
    """
    con = _criar_db(seed)
    _, rows = _rodar_sql(con, "q2_top_alunos_curso.sql")
    assert rows == []


def test_q2_empata_cr_distintos_que_arredondam_para_a_mesma_nota():
    seed = """
    INSERT INTO cursos VALUES (1, 'Física', 'Exatas');
    INSERT INTO alunos VALUES (1, 'A', 1, 2025, 'ativo'), (2, 'B', 1, 2025, 'ativo');
    INSERT INTO disciplinas VALUES (1, 'X', 'X', 2), (2, 'Y', 'Y', 2);
    INSERT INTO matriculas VALUES
      (1, 1, 1, '2025.1', 8.001, 90, 'aprovado'),
      (2, 1, 2, '2025.1', 8.001, 90, 'aprovado'),
      (3, 2, 1, '2025.1', 8.004, 90, 'aprovado'),
      (4, 2, 2, '2025.1', 8.004, 90, 'aprovado');
    """
    con = _criar_db(seed)
    _, rows = _rodar_sql(con, "q2_top_alunos_curso.sql")
    assert [(r["aluno_id"], r["cr"], r["posicao"]) for r in rows] == [(1, 8.0, 1), (2, 8.0, 1)]


def test_q3_evolucao_lag_variacao_e_media_acumulada():
    con = _criar_db(SEED_COMPLETO)
    cols, rows = _rodar_sql(con, "q3_evolucao_semestral.sql")
    assert cols == [
        "aluno_id", "aluno_nome", "semestre",
        "media_semestre", "media_anterior", "variacao", "media_acumulada",
    ]
    alice = [r for r in rows if r["aluno_id"] == 1]
    assert alice == [
        {
            "aluno_id": 1, "aluno_nome": "Alice", "semestre": "2024.1",
            "media_semestre": 7.0, "media_anterior": None, "variacao": None, "media_acumulada": 7.0,
        },
        {
            "aluno_id": 1, "aluno_nome": "Alice", "semestre": "2024.2",
            "media_semestre": 10.0, "media_anterior": 7.0, "variacao": 3.0, "media_acumulada": 8.5,
        },
    ]
    # Gabi (só trancadas) não deve aparecer em q3
    assert all(r["aluno_id"] != 7 for r in rows)


def test_q3_tres_semestres_queda_e_recuperacao():
    seed = """
    INSERT INTO cursos VALUES (1, 'Med', 'Saúde');
    INSERT INTO alunos VALUES (1, 'Lara', 1, 2023, 'ativo');
    INSERT INTO disciplinas VALUES (1, 'M1', 'Anatomia', 4), (2, 'M2', 'Bio', 2);
    INSERT INTO matriculas VALUES
      (1, 1, 1, '2023.1', 8.0, 90, 'aprovado'),
      (2, 1, 1, '2023.2', 5.0, 80, 'reprovado'),
      (3, 1, 2, '2024.1', 8.0, 95, 'aprovado');
    """
    con = _criar_db(seed)
    _, rows = _rodar_sql(con, "q3_evolucao_semestral.sql")
    assert [(r["semestre"], r["media_semestre"], r["media_anterior"], r["variacao"], r["media_acumulada"]) for r in rows] == [
        ("2023.1", 8.0, None, None, 8.0),
        ("2023.2", 5.0, 8.0, -3.0, 6.5),
        ("2024.1", 8.0, 5.0, 3.0, 7.0),
    ]


def test_q3_aluno_com_semestre_intermediario_trancado_pula_trancado():
    seed = """
    INSERT INTO cursos VALUES (1, 'Dir', 'Humanas');
    INSERT INTO alunos VALUES (1, 'Rui', 1, 2024, 'ativo');
    INSERT INTO disciplinas VALUES (1, 'D1', 'Civil', 4);
    INSERT INTO matriculas VALUES
      (1, 1, 1, '2024.1', 7.0, 90, 'aprovado'),
      (2, 1, 1, '2024.2', NULL, 0, 'trancado'),
      (3, 1, 1, '2025.1', 8.5, 95, 'aprovado');
    """
    con = _criar_db(seed)
    _, rows = _rodar_sql(con, "q3_evolucao_semestral.sql")
    assert len(rows) == 2
    assert rows[1]["semestre"] == "2025.1"
    assert rows[1]["media_anterior"] == 7.0
    assert rows[1]["variacao"] == 1.5


def test_q4_evasao_coorte_exclui_transferidos_e_ordena():
    con = _criar_db(SEED_COMPLETO)
    cols, rows = _rodar_sql(con, "q4_evasao_coorte.sql")
    assert cols == ["curso_id", "curso_nome", "ano_ingresso", "total_coorte", "evadidos", "taxa_evasao_pct"]
    # Curso 2 / 2024: Gabi(ativo), Hugo(evadido), Iris(evadido) -> 2/3 = 66.67%
    # Curso 1 / 2024: Alice(ativo), Bruno(ativo), Carla(evadido) [Daniel transferido fora!] -> 1/3 = 33.33%
    # Curso 1 / 2025: Eva(ativo), Fabio(concluido) -> 0/2 = 0.0%
    # Curso 2 / 2025: João(transferido apenas) -> excluída!
    assert rows == [
        {"curso_id": 2, "curso_nome": "Letras", "ano_ingresso": 2024, "total_coorte": 3, "evadidos": 2, "taxa_evasao_pct": 66.67},
        {"curso_id": 1, "curso_nome": "Engenharia Ambiental", "ano_ingresso": 2024, "total_coorte": 3, "evadidos": 1, "taxa_evasao_pct": 33.33},
        {"curso_id": 1, "curso_nome": "Engenharia Ambiental", "ano_ingresso": 2025, "total_coorte": 2, "evadidos": 0, "taxa_evasao_pct": 0.0},
    ]


def test_q4_desempate_ordenacao_por_curso_e_ano():
    seed = """
    INSERT INTO cursos VALUES (1, 'A', 'X'), (2, 'B', 'X');
    INSERT INTO alunos VALUES
      (1, 'U1', 2, 2023, 'evadido'), (2, 'U2', 2, 2023, 'ativo'),
      (3, 'U3', 1, 2024, 'evadido'), (4, 'U4', 1, 2024, 'ativo'),
      (5, 'U5', 1, 2023, 'evadido'), (6, 'U6', 1, 2023, 'ativo');
    """
    con = _criar_db(seed)
    _, rows = _rodar_sql(con, "q4_evasao_coorte.sql")
    assert [(r["curso_id"], r["ano_ingresso"], r["taxa_evasao_pct"]) for r in rows] == [
        (1, 2023, 50.0),
        (1, 2024, 50.0),
        (2, 2023, 50.0),
    ]


def test_banco_totalmente_vazio_todas_consultas_sem_erro():
    con = _criar_db("")
    for arq in (
        "q1_desempenho_cursos.sql",
        "q2_top_alunos_curso.sql",
        "q3_evolucao_semestral.sql",
        "q4_evasao_coorte.sql",
    ):
        _, rows = _rodar_sql(con, arq)
        assert rows == []
