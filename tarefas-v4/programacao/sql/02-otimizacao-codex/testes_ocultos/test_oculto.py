import sqlite3
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def banco():
    db = sqlite3.connect(':memory:')
    db.execute("""CREATE TABLE envios (id INTEGER PRIMARY KEY, centro TEXT NOT NULL,
                  situacao TEXT NOT NULL, ocorrido_em TEXT NOT NULL, peso_g INTEGER NOT NULL)""")
    db.executemany('INSERT INTO envios VALUES (?, ?, ?, ?, ?)', [
        (10, 'sUL', 'entregue', '2026-02-10T00:00:00', 900),
        (11, 'Sul', 'entregue', '2026-02-10T08:00:00', 600),
        (12, 'Sul', 'entregue', '2026-02-10T08:00:00', 700),
        (13, 'Sul', 'entregue', '2026-02-11T23:59:59', 200),
        (14, 'Sul', 'previsto', '2026-02-11T11:00:00', 300),
        (15, 'Norte', 'entregue', '2026-02-11T11:00:00', 800),
        (16, 'Sul', 'entregue', '2026-02-12T00:00:00', 100),
        (17, 'Sul', 'entregue', '2026-02-09T23:59:59', 500),
        (18, 'Sul', 'entregue', '9999-12-31T23:59:59', 400),
    ])
    db.executescript((ROOT / 'indices.sql').read_text(encoding='utf-8'))
    yield db
    db.close()


def consultar(banco, plano=False, **parametros):
    valores = dict(centro='sul', inicio='2026-02-10', fim='2026-02-11', limite=20)
    valores.update(parametros)
    sql = (ROOT / 'buscar.sql').read_text(encoding='utf-8')
    return banco.execute(('EXPLAIN QUERY PLAN ' if plano else '') + sql, valores).fetchall()


def test_limites_inclusivos_e_exclusao_dos_dias_vizinhos(banco):
    assert consultar(banco) == [
        (13, '2026-02-11T23:59:59', 200),
        (12, '2026-02-10T08:00:00', 700),
        (11, '2026-02-10T08:00:00', 600),
        (10, '2026-02-10T00:00:00', 900),
    ]


def test_centro_sem_distincao_de_caixa(banco):
    assert consultar(banco, centro='NORTE') == [(15, '2026-02-11T11:00:00', 800)]


def test_somente_entregues(banco):
    assert consultar(banco, inicio='2026-02-11') == [(13, '2026-02-11T23:59:59', 200)]


def test_limite_e_desempate(banco):
    assert [linha[0] for linha in consultar(banco, fim='2026-02-10', limite=1)] == [12]


def test_limite_zero(banco):
    assert consultar(banco, limite=0) == []


def test_intervalo_invertido(banco):
    assert consultar(banco, inicio='2026-02-11', fim='2026-02-10') == []


def test_centro_ausente(banco):
    assert consultar(banco, centro='Oeste') == []


def test_ultimo_dia_representavel(banco):
    assert consultar(banco, inicio='9999-12-31', fim='9999-12-31') == [(18, '9999-12-31T23:59:59', 400)]


def test_plano_busca_centro_e_ambos_os_limites_no_indice(banco):
    detalhes = [linha[-1].lower() for linha in consultar(banco, plano=True)]
    assert any(
        'search ' in d and 'index ' in d and ('centro=?' in d or '<expr>=?' in d)
        and 'ocorrido_em>?' in d and 'ocorrido_em<?' in d
        for d in detalhes
    ), detalhes


def test_plano_dispensa_ordenacao_temporaria(banco):
    assert all('temp b-tree' not in linha[-1].lower() for linha in consultar(banco, plano=True))
