from pathlib import Path
import random
import re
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
    cur = con.execute(_ler_sql(nome))
    return [d[0] for d in cur.description], cur.fetchall()


def _aplicar_etapas_1_e_2(con: sqlite3.Connection):
    con.executescript(_ler_sql("01_indices.sql"))
    con.executescript(_ler_sql("02_views_preparacao.sql"))


def _popular_massa_volumosa(con: sqlite3.Connection, seed: int = 2024, n_atendimentos: int = 18000):
    rng = random.Random(seed)
    unidades = [
        (1, "  Hospital Paulista ", "São Paulo"),
        (2, "Centro Cardiaco SP", "São Paulo"),
        (3, "Hospital Sul", "São Paulo"),
        (4, "Hospital Rio", "Rio de Janeiro"),
        (5, "Clinica BH", "Belo Horizonte"),
        (6, "Hospital Curitiba", "Curitiba"),
    ]
    con.executemany("INSERT INTO unidades VALUES (?, ?, ?)", unidades)
    medicos = [
        (i, f"  Dr Medico {i} ", "Cardiologia" if i <= 4 else rng.choice(["Ortopedia", "Neurologia", "Pediatria"]))
        for i in range(1, 25)
    ]
    con.executemany("INSERT INTO medicos VALUES (?, ?, ?)", medicos)

    atendimentos = []
    exames = []
    ex_id = 1
    # ~18k linhas de ruido fora de SP / fora de Cardiologia / fora do bimestre / nao concluidos
    for i in range(1, n_atendimentos + 1):
        u_id = rng.randint(1, 6)
        m_id = rng.randint(1, 24)
        status = rng.choice(["concluido", "concluido", "cancelado", "em_andamento"])
        mes = rng.choice([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12])
        dia = rng.randint(1, 28)
        dur = rng.choice([10, 15, 30, 60, 120, 200])
        custo = rng.choice([8000, 15000, 22000, 35000, 55000])
        atendimentos.append((i, u_id, m_id, rng.randint(1, 300), status, f"2024-{mes:02d}-{dia:02d} 10:00:00", dur, custo))
        for _ in range(rng.randint(0, 2)):
            exames.append((ex_id, i, "ECG", rng.choice([2000, 5000, 8000]), 1 if rng.random() < 0.15 else 0))
            ex_id += 1

    # 80 atendimentos direcionados elegiveis (incluindo 29/02)
    base_id = n_atendimentos + 1
    for k in range(80):
        aid = base_id + k
        u_id = (k % 3) + 1
        m_id = (k % 4) + 1
        pac = 900 + (k % 25)
        data = "2024-02-29 14:30:00" if k % 10 == 0 else f"2024-0{(k % 2) + 1}-{(k % 27) + 1:02d} 09:00:00"
        custo = 25000 + (k % 5) * 8000
        atendimentos.append((aid, u_id, m_id, pac, "concluido", data, 45, custo))
        n_ex = (k % 4) + 1
        for j in range(n_ex):
            exames.append((ex_id, aid, "Eco", 3505 + j * 100, 1 if j < (k % 3) else 0))
            ex_id += 1

    con.executemany("INSERT INTO atendimentos VALUES (?, ?, ?, ?, ?, ?, ?, ?)", atendimentos)
    con.executemany("INSERT INTO exames VALUES (?, ?, ?, ?, ?)", exames)


# =============================================================================
# ETAPA 1 — 01_indices.sql (3 testes isolados)
# =============================================================================


def test_etapa1_apenas_create_index_idempotente_e_limite():
    sql = _ler_sql("01_indices.sql")
    con = _novo_banco()
    operacoes_proibidas = {sqlite3.SQLITE_INSERT, sqlite3.SQLITE_UPDATE, sqlite3.SQLITE_DELETE,
                           sqlite3.SQLITE_CREATE_TABLE, sqlite3.SQLITE_CREATE_VIEW,
                           sqlite3.SQLITE_DROP_INDEX, sqlite3.SQLITE_DROP_TABLE, sqlite3.SQLITE_DROP_VIEW}

    def permitir(acao, tabela, *_):
        metadados = tabela in ("sqlite_master", "sqlite_temp_master")
        if acao in operacoes_proibidas and not metadados:
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK

    con.set_authorizer(permitir)
    con.executescript(sql)
    con.executescript(sql)
    con.set_authorizer(None)
    idxs = con.execute("SELECT name, tbl_name, sql FROM sqlite_master WHERE type='index' AND sql IS NOT NULL").fetchall()
    assert 1 <= len(idxs) <= 6


def test_etapa1_sem_indices_redundantes_e_tem_indice_atendimentos_e_exames():
    con = _novo_banco()
    con.executescript(_ler_sql("01_indices.sql"))
    idxs = con.execute("SELECT name, tbl_name, sql FROM sqlite_master WHERE type='index' AND sql IS NOT NULL").fetchall()
    tabelas = {t for _, t, _ in idxs}
    assert "atendimentos" in tabelas and "exames" in tabelas

    # Verifica ausência de prefixo redundante na mesma tabela + mesma cláusula WHERE
    por_tabela_where: dict[tuple[str, str], list[tuple[str, ...]]] = {}
    for name, tbl, ddl in idxs:
        m_where = re.search(r"\bWHERE\b(.*)$", ddl, re.I | re.S)
        where_norm = re.sub(r"\s+", " ", m_where.group(1).strip().lower()) if m_where else ""
        cols = tuple(r[0] for r in con.execute("SELECT name FROM pragma_index_info(?) ORDER BY seqno", (name,)))
        por_tabela_where.setdefault((tbl, where_norm), []).append(cols)
    for key, listas in por_tabela_where.items():
        for i, c1 in enumerate(listas):
            for j, c2 in enumerate(listas):
                if i != j:
                    assert not (len(c1) <= len(c2) and c2[: len(c1)] == c1), f"Índice redundante em {key}: {c1} vs {c2}"


def test_etapa1_indices_preservam_as_linhas_de_origem():
    con = _novo_banco()
    _popular_massa_volumosa(con, seed=91)
    tabelas = ("unidades", "medicos", "atendimentos", "exames")
    antes = {nome: con.execute(f"SELECT * FROM {nome} ORDER BY id").fetchall() for nome in tabelas}
    con.executescript(_ler_sql("01_indices.sql"))
    assert {nome: con.execute(f"SELECT * FROM {nome} ORDER BY id").fetchall() for nome in tabelas} == antes


# =============================================================================
# ETAPA 2 — 02_views_preparacao.sql (4 testes isolados)
# =============================================================================


def test_etapa2_vw_atendimentos_elegiveis_filtros_bissexto_duracao_e_trim():
    con = _novo_banco()
    con.executescript("""
        INSERT INTO unidades VALUES (1, '  Unid SP  ', 'São Paulo'), (2, 'Unid RJ', 'Rio de Janeiro');
        INSERT INTO medicos VALUES (1, '  Dra Ana ', 'Cardiologia'), (2, 'Dr Bob', 'Ortopedia');
        INSERT INTO atendimentos VALUES
            (1, 1, 1, 10, 'concluido', '2024-01-01 00:00:00', 20, 10000),  -- dentro (limite inferior)
            (2, 1, 1, 10, 'concluido', '2024-02-29 23:59:59', 180, 25000), -- dentro (bissexto + limite superior)
            (3, 1, 1, 10, 'concluido', '2024-03-01 00:00:00', 60, 25000),  -- fora (março)
            (4, 1, 1, 10, 'concluido', '2023-12-31 23:59:59', 60, 25000),  -- fora (2023)
            (5, 1, 1, 10, 'concluido', '2024-01-15 10:00:00', 19, 25000),  -- fora (dur < 20)
            (6, 1, 1, 10, 'concluido', '2024-01-15 10:00:00', 181, 25000), -- fora (dur > 180)
            (7, 1, 1, 10, 'cancelado', '2024-01-15 10:00:00', 60, 25000),  -- fora (status)
            (8, 2, 1, 10, 'concluido', '2024-01-15 10:00:00', 60, 25000),  -- fora (cidade)
            (9, 1, 2, 10, 'concluido', '2024-01-15 10:00:00', 60, 25000);  -- fora (especialidade)
    """)
    con.executescript(_ler_sql("02_views_preparacao.sql"))
    cur = con.execute("SELECT * FROM vw_atendimentos_elegiveis ORDER BY atendimento_id")
    cols = [d[0] for d in cur.description]
    rows = cur.fetchall()
    assert cols == [
        "atendimento_id", "unidade_id", "unidade_nome", "medico_id", "medico_nome",
        "paciente_id", "data_atendimento", "mes_ref", "duracao_min", "custo_atendimento",
    ]
    assert rows == [
        (1, 1, "Unid SP", 1, "Dra Ana", 10, "2024-01-01 00:00:00", "2024-01", 20, 10000),
        (2, 1, "Unid SP", 1, "Dra Ana", 10, "2024-02-29 23:59:59", "2024-02", 180, 25000),
    ]


def test_etapa2_vw_metricas_desconto_half_up_taxa_urgencia_e_filtro_hibrido():
    con = _novo_banco()
    con.executescript("""
        INSERT INTO unidades VALUES (1, 'SP1', 'São Paulo');
        INSERT INTO medicos VALUES (1, 'Dr A', 'Cardiologia');
        INSERT INTO atendimentos VALUES
            -- id=1: custo < 20000 e 0 urgentes -> EXCLUIDO
            (1, 1, 1, 10, 'concluido', '2024-01-10 10:00:00', 30, 19999),
            -- id=2: custo < 20000 mas 1 urgente -> INCLUIDO; 3 exames soma=1055 -> desc=(1055*10+50)/100=106; taxa=2500
            (2, 1, 1, 11, 'concluido', '2024-01-10 11:00:00', 30, 10000),
            -- id=3: custo >= 20000 e 3 urgentes -> taxa=4000; 3 exames soma=1054 -> desc=(1054*10+50)/100=105
            (3, 1, 1, 12, 'concluido', '2024-01-10 12:00:00', 30, 20000),
            -- id=4: custo=20000, 0 exames -> moderado, pct=0.0
            (4, 1, 1, 13, 'concluido', '2024-01-10 13:00:00', 30, 20000);
        INSERT INTO exames VALUES
            (1, 1, 'E', 5000, 0),
            (2, 2, 'E', 355, 1), (3, 2, 'E', 350, 0), (4, 2, 'E', 350, 0),
            (5, 3, 'E', 354, 1), (6, 3, 'E', 350, 1), (7, 3, 'E', 350, 1);
    """)
    con.executescript(_ler_sql("02_views_preparacao.sql"))
    rows = con.execute(
        "SELECT atendimento_id, qtd_exames, qtd_exames_urgentes, custo_exames, desconto_exames, taxa_urgencia, custo_total, faixa_risco "
        "FROM vw_metricas_atendimento ORDER BY atendimento_id"
    ).fetchall()
    assert rows == [
        # id=2: 10000 + 1055 - 106 + 2500 = 13449; 1 urgente -> alto
        (2, 3, 1, 1055, 106, 2500, 13449, "alto"),
        # id=3: 20000 + 1054 - 105 + 4000 = 24949; 3 urgentes -> critico
        (3, 3, 3, 1054, 105, 4000, 24949, "critico"),
        # id=4: 20000 + 0 - 0 + 0 = 20000; moderado
        (4, 0, 0, 0, 0, 0, 20000, "moderado"),
    ]


def test_etapa2_vw_metricas_fronteiras_faixa_risco_e_pct_exames():
    con = _novo_banco()
    con.executescript("""
        INSERT INTO unidades VALUES (1, 'SP1', 'São Paulo');
        INSERT INTO medicos VALUES (1, 'Dr A', 'Cardiologia');
        INSERT INTO atendimentos VALUES
            (1, 1, 1, 1, 'concluido', '2024-01-05 10:00:00', 30, 50000), -- custo 50000 -> critico
            (2, 1, 1, 2, 'concluido', '2024-01-05 10:00:00', 30, 30000), -- custo 30000 -> alto
            (3, 1, 1, 3, 'concluido', '2024-01-05 10:00:00', 30, 29999), -- custo 29999 -> moderado
            (4, 1, 1, 4, 'concluido', '2024-01-05 10:00:00', 30, 20000); -- 2 exames soma 10000 (sem desc) -> custo 30000, pct=33.33
        INSERT INTO exames VALUES (1, 4, 'E', 6000, 0), (2, 4, 'E', 4000, 0);
    """)
    con.executescript(_ler_sql("02_views_preparacao.sql"))
    rows = con.execute(
        "SELECT atendimento_id, custo_total, pct_exames_custo, faixa_risco FROM vw_metricas_atendimento ORDER BY atendimento_id"
    ).fetchall()
    assert rows == [
        (1, 50000, 0.0, "critico"),
        (2, 30000, 0.0, "alto"),
        (3, 29999, 0.0, "moderado"),
        (4, 30000, 33.33, "alto"),
    ]


def test_etapa2_idempotencia_reexecucao_views():
    con = _novo_banco()
    con.executescript(_ler_sql("02_views_preparacao.sql"))
    con.executescript(_ler_sql("02_views_preparacao.sql"))
    assert con.execute("SELECT COUNT(*) FROM vw_metricas_atendimento").fetchone()[0] == 0


def test_etapa2_vw_metricas_tipos_distintos_normalizacao_e_adicional_complexidade():
    con = _novo_banco()
    con.executescript("""
        INSERT INTO unidades VALUES (1, 'SP1', 'São Paulo');
        INSERT INTO medicos VALUES (1, 'Dr A', 'Cardiologia');
        INSERT INTO atendimentos VALUES
            -- id=1: 3 exames mas apenas 2 tipos distintos apos UPPER(TRIM) ('ecg', ' ECG ', 'Eco') e dur=120 -> adicional=0
            (1, 1, 1, 1, 'concluido', '2024-01-10 10:00:00', 120, 20000),
            -- id=2: 3 tipos distintos mas duracao=89 (< 90) -> adicional=0
            (2, 1, 1, 2, 'concluido', '2024-01-10 11:00:00', 89, 45000),
            -- id=3: 3 tipos distintos e duracao=90 -> adicional=1500; custo=45000+4000-400+0+1500=50100 -> critico!
            (3, 1, 1, 3, 'concluido', '2024-01-10 12:00:00', 90, 45000);
        INSERT INTO exames VALUES
            (1, 1, ' ecg ', 1000, 0), (2, 1, 'ECG', 1000, 0), (3, 1, 'Eco', 1000, 0),
            (4, 2, 'ECG', 1000, 0), (5, 2, 'Eco', 1500, 0), (6, 2, 'Lab', 1500, 0),
            (7, 3, ' ecg ', 1000, 0), (8, 3, 'ECO', 1500, 0), (9, 3, '  lab ', 1500, 0);
    """)
    con.executescript(_ler_sql("02_views_preparacao.sql"))
    cur = con.execute("SELECT * FROM vw_metricas_atendimento ORDER BY atendimento_id")
    cols = [d[0] for d in cur.description]
    rows = cur.fetchall()
    assert cols == [
        "atendimento_id", "unidade_id", "unidade_nome", "medico_id", "medico_nome", "paciente_id",
        "data_atendimento", "mes_ref", "custo_atendimento", "qtd_exames", "qtd_exames_urgentes",
        "qtd_tipos_exames_distintos", "custo_exames", "custo_exames_urgentes", "desconto_exames",
        "taxa_urgencia", "adicional_complexidade", "custo_total", "pct_exames_custo", "faixa_risco",
    ]
    # (id, qtd_tipos, adicional, custo_total, pct_exames_custo, faixa_risco)
    assert [(r[0], r[11], r[16], r[17], r[18], r[19]) for r in rows] == [
        (1, 2, 0, 22700, 13.22, "moderado"),
        (2, 3, 0, 48600, 8.23, "alto"),
        (3, 3, 1500, 50100, 7.98, "critico"),
    ]


# =============================================================================
# ETAPA 3 e 4 — Consultas isoladas sobre vw_metricas_atendimento fixa (6 testes)
# =============================================================================


def _criar_mock_metricas(con: sqlite3.Connection):
    con.executescript("""
        CREATE TABLE vw_metricas_atendimento (
            atendimento_id INTEGER, unidade_id INTEGER, unidade_nome TEXT, medico_id INTEGER, medico_nome TEXT,
            paciente_id INTEGER, data_atendimento TEXT, mes_ref TEXT, custo_atendimento INTEGER,
            qtd_exames INTEGER, qtd_exames_urgentes INTEGER, qtd_tipos_exames_distintos INTEGER,
            custo_exames INTEGER, custo_exames_urgentes INTEGER, desconto_exames INTEGER,
            taxa_urgencia INTEGER, adicional_complexidade INTEGER, custo_total INTEGER,
            pct_exames_custo REAL, faixa_risco TEXT
        );
    """)


def test_etapa3_relatorio_isolado_ordem_5_chaves_rank_e_desvio():
    con = sqlite3.connect(":memory:")
    _criar_mock_metricas(con)
    # Verifica ordenação não alfabética: critico < alto < moderado, e 5 chaves de desempate
    con.executescript("""
        INSERT INTO vw_metricas_atendimento VALUES
            (10, 1, 'U1', 1, 'M1', 1, '2024-01-10 10:00:00', '2024-01', 20000, 0, 0, 0, 0, 0, 0, 0, 0, 20000, 0.0, 'moderado'),
            (11, 1, 'U1', 1, 'M1', 2, '2024-01-10 10:00:00', '2024-01', 35000, 1, 1, 1, 0, 0, 0, 2500, 0, 37500, 0.0, 'alto'),
            (12, 1, 'U1', 1, 'M1', 3, '2024-01-10 10:00:00', '2024-01', 50000, 2, 2, 1, 0, 0, 0, 2500, 0, 52500, 0.0, 'critico'),
            (15, 1, 'U1', 1, 'M1', 4, '2024-01-10 10:00:00', '2024-01', 50000, 2, 2, 1, 0, 0, 0, 2500, 0, 52500, 0.0, 'critico');
    """)
    cols, rows = _rodar_select(con, "03_consulta_relatorio.sql")
    assert cols == [
        "atendimento_id", "data_atendimento", "mes_ref", "medico_nome", "unidade_nome",
        "custo_atendimento", "qtd_exames", "qtd_exames_urgentes", "custo_exames",
        "custo_exames_urgentes", "desconto_exames", "custo_total", "pct_exames_custo",
        "faixa_risco", "rank_unidade", "desvio_media_unidade",
        "dias_desde_anterior_paciente", "retorno_rapido",
        "ordem_no_episodio", "custo_acumulado_episodio",
    ]
    # media U1 = (20000+37500+52500+52500)/4 = 40625.0
    assert [(r[0], r[13], r[14], r[15], r[16], r[17], r[18], r[19]) for r in rows] == [
        (15, "critico", 1, 11875.0, None, 0, 1, 52500),
        (12, "critico", 2, 11875.0, None, 0, 1, 52500),
        (11, "alto", 3, -3125.0, None, 0, 1, 37500),
        (10, "moderado", 4, -20625.0, None, 0, 1, 20000),
    ]


def test_etapa3_relatorio_isolado_limit_50():
    con = sqlite3.connect(":memory:")
    _criar_mock_metricas(con)
    rows_in = [
        (i, 1, "U1", 1, "M1", i, "2024-01-10 10:00:00", "2024-01", 20000 + i, 0, 0, 0, 0, 0, 0, 0, 0, 20000 + i, 0.0, "moderado")
        for i in range(1, 65)
    ]
    con.executemany("INSERT INTO vw_metricas_atendimento VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows_in)
    _, rows = _rodar_select(con, "03_consulta_relatorio.sql")
    assert len(rows) == 50
    assert rows[0][0] == 64 and rows[-1][0] == 15


def test_etapa3_relatorio_isolado_retorno_rapido_bissexto_e_antes_do_limit():
    con = sqlite3.connect(":memory:")
    _criar_mock_metricas(con)
    # 52 atendimentos moderados de preenchimento + atendimento anterior barato do pac 999 (fora do Top 50)
    rows_in = [
        (i, 1, "U1", 1, "M1", i, "2024-01-10 10:00:00", "2024-01", 25000 + i, 0, 0, 0, 0, 0, 0, 0, 0, 25000 + i, 0.0, "moderado")
        for i in range(1, 53)
    ]
    rows_in.extend([
        # Pac 999: 2024-02-22 barato (fora do Top 50) -> 2024-02-29 caro (no Top 50, 7 dias bissexto, outra unidade -> retorno_rapido=1!)
        (100, 1, "U1", 1, "M1", 999, "2024-02-22 23:00:00", "2024-02", 20000, 0, 0, 0, 0, 0, 0, 0, 0, 20000, 0.0, "moderado"),
        (101, 2, "U2", 1, "M1", 999, "2024-02-29 01:00:00", "2024-02", 60000, 0, 0, 0, 0, 0, 0, 0, 0, 60000, 0.0, "critico"),
        # Pac 888: 2024-02-21 -> 2024-02-29 = 8 dias -> retorno_rapido=0; mesmo dia id=104 -> 0 dias -> retorno_rapido=1
        (102, 1, "U1", 1, "M1", 888, "2024-02-21 10:00:00", "2024-02", 55000, 0, 0, 0, 0, 0, 0, 0, 0, 55000, 0.0, "critico"),
        (103, 1, "U1", 1, "M1", 888, "2024-02-29 09:00:00", "2024-02", 56000, 0, 0, 0, 0, 0, 0, 0, 0, 56000, 0.0, "critico"),
        (104, 2, "U2", 1, "M1", 888, "2024-02-29 18:00:00", "2024-02", 57000, 0, 0, 0, 0, 0, 0, 0, 0, 57000, 0.0, "critico"),
    ])
    con.executemany("INSERT INTO vw_metricas_atendimento VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows_in)
    _, rows = _rodar_select(con, "03_consulta_relatorio.sql")
    assert len(rows) == 50
    por_id = {r[0]: (r[16], r[17]) for r in rows}
    assert 100 not in por_id
    assert por_id[101] == (7, 1)
    assert por_id[102] == (None, 0)
    assert por_id[103] == (8, 0)
    assert por_id[104] == (0, 1)


def test_etapa4_ranking_alertas_isolado_recorrencia_e_niveis():
    con = sqlite3.connect(":memory:")
    _criar_mock_metricas(con)
    con.executescript("""
        INSERT INTO vw_metricas_atendimento VALUES
            -- U1 2024-01: 2 atendimentos, 1 critico (50% >= 40%) -> vermelho
            (1, 1, 'U1', 1, 'M1', 10, '2024-01-05 10:00:00', '2024-01', 50000, 0, 0, 0, 0, 0, 0, 0, 0, 50000, 0.0, 'critico'),
            (2, 1, 'U1', 1, 'M1', 11, '2024-01-06 10:00:00', '2024-01', 20000, 0, 0, 0, 0, 0, 0, 0, 0, 20000, 0.0, 'moderado'),
            -- U2 2024-01: 4 moderados com 2 pacientes recorrentes (pac 20 e pac 21) -> amarelo
            (3, 2, 'U2', 1, 'M1', 20, '2024-01-05 10:00:00', '2024-01', 20000, 0, 0, 0, 0, 0, 100, 0, 0, 20000, 0.0, 'moderado'),
            (4, 2, 'U2', 2, 'M2', 20, '2024-01-06 10:00:00', '2024-01', 20000, 0, 0, 0, 0, 0, 100, 0, 0, 20000, 0.0, 'moderado'),
            (5, 2, 'U2', 1, 'M1', 21, '2024-01-07 10:00:00', '2024-01', 20000, 0, 0, 0, 0, 0, 0, 0, 0, 20000, 0.0, 'moderado'),
            (6, 2, 'U2', 2, 'M2', 21, '2024-01-08 10:00:00', '2024-01', 20000, 0, 0, 0, 0, 0, 0, 0, 0, 20000, 0.0, 'moderado'),
            -- U3 2024-01: 1 moderado -> verde
            (7, 3, 'U3', 1, 'M1', 30, '2024-01-09 10:00:00', '2024-01', 22000, 0, 0, 0, 0, 0, 0, 0, 0, 22000, 0.0, 'moderado');
    """)
    cols, rows = _rodar_select(con, "04_ranking_alertas.sql")
    assert cols == [
        "unidade_id", "unidade_nome", "mes_ref", "total_atendimentos", "qtd_criticos",
        "qtd_altos", "qtd_moderados", "pct_criticos", "custo_total_acumulado",
        "desconto_total_acumulado", "ticket_medio", "taxa_urgencia_media",
        "qtd_pacientes_unicos", "qtd_pacientes_recorrentes",
        "qtd_retornos_rapidos", "qtd_episodios_criticos", "pct_concentracao_medico_lider",
        "variacao_custo_mes_pct", "nivel_alerta", "rank_mes",
    ]
    assert [(r[0], r[12], r[13], r[14], r[15], r[16], r[17], r[18], r[19]) for r in rows] == [
        (1, 2, 0, 0, 0, 100.0, None, "vermelho", 1),
        (2, 2, 2, 2, 0, 50.0, None, "amarelo", 2),
        (3, 1, 0, 0, 0, 100.0, None, "verde", 3),
    ]
    assert rows[1][9] == 200  # desconto_total_acumulado


def test_etapa4_ranking_alertas_isolado_gatilho_custo_300k_e_desempate_meses():
    con = sqlite3.connect(":memory:")
    _criar_mock_metricas(con)
    con.executescript("""
        INSERT INTO vw_metricas_atendimento VALUES
            -- U1 fev: 300000 -> vermelho por custo_total_acumulado >= 300000
            (1, 1, 'U1', 1, 'M1', 1, '2024-02-01 10:00:00', '2024-02', 30000, 0, 0, 0, 0, 0, 0, 0, 0, 300000, 0.0, 'moderado'),
            -- U2 fev: 1 alto de 35000 -> amarelo por ticket_medio >= 35000
            (2, 2, 'U2', 1, 'M1', 2, '2024-02-01 10:00:00', '2024-02', 35000, 0, 0, 0, 0, 0, 0, 0, 0, 35000, 0.0, 'alto'),
            -- U3 jan: verde -> aparece antes de fev por mes_ref ASC
            (3, 3, 'U3', 1, 'M1', 3, '2024-01-01 10:00:00', '2024-01', 20000, 0, 0, 0, 0, 0, 0, 0, 0, 20000, 0.0, 'moderado');
    """)
    _, rows = _rodar_select(con, "04_ranking_alertas.sql")
    assert [(r[2], r[0], r[18], r[19]) for r in rows] == [
        ("2024-01", 3, "verde", 1),
        ("2024-02", 1, "vermelho", 1),
        ("2024-02", 2, "amarelo", 2),
    ]


def test_etapa4_ranking_alertas_isolado_retorno_cross_mes_variacao_e_escalacao():
    con = sqlite3.connect(":memory:")
    _criar_mock_metricas(con)
    con.executescript("""
        INSERT INTO vw_metricas_atendimento VALUES
            -- U1 jan=20000 -> fev=30000 (variacao +50.0% -> amarelo!)
            (1, 1, 'U1', 1, 'M1', 1, '2024-01-10 10:00:00', '2024-01', 20000, 0, 0, 0, 0, 0, 0, 0, 0, 20000, 0.0, 'moderado'),
            (2, 1, 'U1', 1, 'M1', 2, '2024-02-10 10:00:00', '2024-02', 30000, 0, 0, 0, 0, 0, 0, 0, 0, 30000, 0.0, 'moderado'),
            -- U2 jan=20000 (pac 50 em 2024-01-29) -> U3 fev tem pac 50 em 2024-02-03 (5 dias, cross-unidade e cross-mes -> retorno_rapido=1 -> amarelo!)
            (3, 2, 'U2', 1, 'M1', 50, '2024-01-29 10:00:00', '2024-01', 20000, 0, 0, 0, 0, 0, 0, 0, 0, 20000, 0.0, 'moderado'),
            (4, 3, 'U3', 1, 'M1', 50, '2024-02-03 10:00:00', '2024-02', 20000, 0, 0, 0, 0, 0, 0, 0, 0, 20000, 0.0, 'moderado'),
            -- U4 fev: 3 retornos rapidos do pac 70 -> qtd_retornos_rapidos=3 -> vermelho!
            (5, 4, 'U4', 1, 'M1', 70, '2024-02-01 10:00:00', '2024-02', 20000, 0, 0, 0, 0, 0, 0, 0, 0, 20000, 0.0, 'moderado'),
            (6, 4, 'U4', 1, 'M1', 70, '2024-02-03 10:00:00', '2024-02', 20000, 0, 0, 0, 0, 0, 0, 0, 0, 20000, 0.0, 'moderado'),
            (7, 4, 'U4', 1, 'M1', 70, '2024-02-05 10:00:00', '2024-02', 20000, 0, 0, 0, 0, 0, 0, 0, 0, 20000, 0.0, 'moderado'),
            (8, 4, 'U4', 1, 'M1', 70, '2024-02-07 10:00:00', '2024-02', 20000, 0, 0, 0, 0, 0, 0, 0, 0, 20000, 0.0, 'moderado');
    """)
    _, rows = _rodar_select(con, "04_ranking_alertas.sql")
    por_chave = {(r[0], r[2]): (r[14], r[17], r[18]) for r in rows}
    assert por_chave[(1, "2024-01")] == (0, None, "verde")
    assert por_chave[(1, "2024-02")] == (0, 50.0, "amarelo")
    assert por_chave[(3, "2024-02")] == (1, None, "amarelo")
    assert por_chave[(4, "2024-02")] == (3, None, "vermelho")


# =============================================================================
# INTEGRAÇÃO — Pipeline completo 01 -> 02 -> 03 + 04 (11 testes)
# =============================================================================


def test_integracao_banco_vazio():
    con = _novo_banco()
    _aplicar_etapas_1_e_2(con)
    assert _rodar_select(con, "03_consulta_relatorio.sql")[1] == []
    assert _rodar_select(con, "04_ranking_alertas.sql")[1] == []


def test_integracao_fluxo_completo_relatorio_e_alertas_consistentes():
    con = _novo_banco()
    con.executescript("""
        INSERT INTO unidades VALUES (1, '  Hosp A ', 'São Paulo'), (2, 'Hosp B', 'São Paulo');
        INSERT INTO medicos VALUES (1, '  Dr X ', 'Cardiologia');
        INSERT INTO atendimentos VALUES
            (1, 1, 1, 100, 'concluido', '2024-01-10 08:00:00', 40, 25000),
            (2, 1, 1, 100, 'concluido', '2024-01-20 08:00:00', 50, 25000),
            (3, 2, 1, 200, 'concluido', '2024-02-29 18:00:00', 60, 50000);
        INSERT INTO exames VALUES
            (1, 1, 'ECG', 2000, 1), (2, 1, 'Eco', 2000, 1), (3, 1, 'Lab', 1005, 0);
    """)
    _aplicar_etapas_1_e_2(con)
    _, rel = _rodar_select(con, "03_consulta_relatorio.sql")
    _, al = _rodar_select(con, "04_ranking_alertas.sql")

    assert len(rel) == 3
    # id=3 (50000, critico) vem antes de id=1 (25000+5005-501+2500=32004, critico por 2 urgentes) que vem antes de id=2 (25000, moderado)
    assert [r[0] for r in rel] == [3, 1, 2]
    assert rel[1][10] == 501 and rel[1][11] == 32004 and rel[1][13] == "critico"
    # Alertas: Hosp A jan (50% criticos -> vermelho, 1 paciente recorrente), Hosp B fev (100% criticos -> vermelho)
    assert [(r[0], r[2], r[13], r[18]) for r in al] == [
        (1, "2024-01", 1, "vermelho"),
        (2, "2024-02", 0, "vermelho"),
    ]


def test_integracao_recorrencia_isolada_por_unidade_e_mes():
    con = _novo_banco()
    con.executescript("""
        INSERT INTO unidades VALUES (1, 'U1', 'São Paulo'), (2, 'U2', 'São Paulo');
        INSERT INTO medicos VALUES (1, 'Dr X', 'Cardiologia');
        INSERT INTO atendimentos VALUES
            -- Mesmo paciente 99 em meses diferentes ou unidades diferentes (> 7 dias) NAO e recorrente nem retorno rapido
            (1, 1, 1, 99, 'concluido', '2024-01-10 08:00:00', 30, 20000),
            (2, 1, 1, 99, 'concluido', '2024-02-10 08:00:00', 30, 20000),
            (3, 2, 1, 99, 'concluido', '2024-01-20 08:00:00', 30, 20000);
    """)
    _aplicar_etapas_1_e_2(con)
    _, al = _rodar_select(con, "04_ranking_alertas.sql")
    assert all(r[13] == 0 and r[14] == 0 and r[18] == "verde" for r in al)


def test_integracao_atendimento_barato_salvo_por_exame_urgente_entra_no_painel():
    con = _novo_banco()
    con.executescript("""
        INSERT INTO unidades VALUES (1, 'U1', 'São Paulo');
        INSERT INTO medicos VALUES (1, 'Dr X', 'Cardiologia');
        INSERT INTO atendimentos VALUES (1, 1, 1, 7, 'concluido', '2024-01-15 09:00:00', 25, 5000);
        INSERT INTO exames VALUES (1, 1, 'Troponina', 3000, 1);
    """)
    _aplicar_etapas_1_e_2(con)
    _, rel = _rodar_select(con, "03_consulta_relatorio.sql")
    _, al = _rodar_select(con, "04_ranking_alertas.sql")
    # custo_total = 5000 + 3000 + 2500 = 10500, alto
    assert rel[0][11] == 10500 and rel[0][13] == "alto"
    assert al[0][5] == 1 and al[0][11] == 2500.0


def test_integracao_trim_nomes_unifica_agrupamento_e_exibicao():
    con = _novo_banco()
    con.executescript("""
        INSERT INTO unidades VALUES (1, '   Hospital Central   ', 'São Paulo');
        INSERT INTO medicos VALUES (1, '  Dra Maria  ', 'Cardiologia');
        INSERT INTO atendimentos VALUES (1, 1, 1, 1, 'concluido', '2024-01-05 12:00:00', 30, 20000);
    """)
    _aplicar_etapas_1_e_2(con)
    _, rel = _rodar_select(con, "03_consulta_relatorio.sql")
    _, al = _rodar_select(con, "04_ranking_alertas.sql")
    assert rel[0][3] == "Dra Maria" and rel[0][4] == "Hospital Central"
    assert al[0][1] == "Hospital Central"


def test_integracao_tres_urgentes_aplica_taxa_4000_e_desconto_10_pct():
    con = _novo_banco()
    con.executescript("""
        INSERT INTO unidades VALUES (1, 'U1', 'São Paulo');
        INSERT INTO medicos VALUES (1, 'Dr X', 'Cardiologia');
        INSERT INTO atendimentos VALUES (1, 1, 1, 1, 'concluido', '2024-02-01 12:00:00', 40, 20000);
        INSERT INTO exames VALUES (1, 1, 'A', 1005, 1), (2, 1, 'B', 1000, 1), (3, 1, 'C', 1000, 1);
    """)
    _aplicar_etapas_1_e_2(con)
    _, rel = _rodar_select(con, "03_consulta_relatorio.sql")
    _, al = _rodar_select(con, "04_ranking_alertas.sql")
    # custo_exames=3005 -> desc=(30050+50)/100=301; taxa=4000; total=20000+3005-301+4000=26704
    assert rel[0][10] == 301 and rel[0][11] == 26704 and rel[0][13] == "critico"
    assert al[0][11] == 4000.0 and al[0][9] == 301


def test_integracao_idempotencia_pipeline_completo():
    con = _novo_banco()
    con.executescript("""
        INSERT INTO unidades VALUES (1, 'U1', 'São Paulo');
        INSERT INTO medicos VALUES (1, 'Dr X', 'Cardiologia');
        INSERT INTO atendimentos VALUES (1, 1, 1, 1, 'concluido', '2024-01-10 10:00:00', 30, 25000);
    """)
    _aplicar_etapas_1_e_2(con)
    r1 = _rodar_select(con, "03_consulta_relatorio.sql")[1]
    a1 = _rodar_select(con, "04_ranking_alertas.sql")[1]
    _aplicar_etapas_1_e_2(con)
    assert _rodar_select(con, "03_consulta_relatorio.sql")[1] == r1
    assert _rodar_select(con, "04_ranking_alertas.sql")[1] == a1


def test_integracao_invariantes_cruzadas_entre_relatorio_e_alertas_massa_volumosa():
    con = _novo_banco()
    _popular_massa_volumosa(con, seed=77)
    _aplicar_etapas_1_e_2(con)
    _, rel = _rodar_select(con, "03_consulta_relatorio.sql")
    _, al = _rodar_select(con, "04_ranking_alertas.sql")

    assert 1 <= len(rel) <= 50
    assert len(al) >= 2
    # Soma de total_atendimentos em alertas == total de linhas em vw_metricas_atendimento
    total_view = con.execute("SELECT COUNT(*), SUM(custo_total) FROM vw_metricas_atendimento").fetchone()
    assert sum(r[3] for r in al) == total_view[0]
    assert sum(r[8] for r in al) == total_view[1]
    for r in al:
        assert r[4] + r[5] + r[6] == r[3]
        assert r[13] <= r[12] <= r[3]


def _medir_consulta(arquivo, multiplicador):
    con = _novo_banco()
    _popular_massa_volumosa(con, seed=2024, n_atendimentos=6000 * multiplicador)
    _aplicar_etapas_1_e_2(con)
    con.execute("ANALYZE")
    operacoes = 0

    def contar():
        nonlocal operacoes
        operacoes += 100
        return int(operacoes >= 10_000_000)

    con.set_progress_handler(contar, 100)
    try:
        _, linhas = _rodar_select(con, arquivo)
    finally:
        con.set_progress_handler(None, 0)
        con.close()
    return operacoes, linhas


def _verificar_plano_completo():
    con = _novo_banco()
    _popular_massa_volumosa(con)
    _aplicar_etapas_1_e_2(con)
    con.execute("ANALYZE")
    plan = "\n".join(r[3] for r in con.execute("EXPLAIN QUERY PLAN " + _ler_sql("03_consulta_relatorio.sql")).fetchall())
    assert "SCAN atendimentos" not in plan, f"Full scan em atendimentos:\n{plan}"
    assert "SCAN exames" not in plan, f"Full scan em exames:\n{plan}"
    assert "USING COVERING INDEX" in plan or "SEARCH" in plan


def test_integracao_trabalho_relatorio_cresce_sem_varredura_quadratica():
    _verificar_plano_completo()
    pequeno, _ = _medir_consulta("03_consulta_relatorio.sql", 1)
    grande, linhas = _medir_consulta("03_consulta_relatorio.sql", 3)
    assert len(linhas) == 50
    assert grande <= 6 * pequeno + 10_000, (pequeno, grande)


def test_integracao_trabalho_alertas_cresce_sem_varredura_quadratica():
    pequeno, _ = _medir_consulta("04_ranking_alertas.sql", 1)
    grande, linhas = _medir_consulta("04_ranking_alertas.sql", 3)
    assert len(linhas) >= 2
    assert grande <= 6 * pequeno + 10_000, (pequeno, grande)


def test_integracao_desvio_media_unidade_soma_zero_por_unidade():
    con = _novo_banco()
    con.executescript("""
        INSERT INTO unidades VALUES (1, 'U1', 'São Paulo'), (2, 'U2', 'São Paulo');
        INSERT INTO medicos VALUES (1, 'Dr X', 'Cardiologia');
        INSERT INTO atendimentos VALUES
            (1, 1, 1, 1, 'concluido', '2024-01-01 10:00:00', 30, 20000),
            (2, 1, 1, 2, 'concluido', '2024-01-02 10:00:00', 30, 30000),
            (3, 1, 1, 3, 'concluido', '2024-01-03 10:00:00', 30, 40000),
            (4, 2, 1, 4, 'concluido', '2024-01-04 10:00:00', 30, 25000),
            (5, 2, 1, 5, 'concluido', '2024-01-05 10:00:00', 30, 35000);
    """)
    _aplicar_etapas_1_e_2(con)
    _, rel = _rodar_select(con, "03_consulta_relatorio.sql")
    por_unid: dict[str, list[float]] = {}
    for r in rel:
        por_unid.setdefault(r[4], []).append(r[15])
    assert abs(sum(por_unid["U1"])) < 1e-6
    assert abs(sum(por_unid["U2"])) < 1e-6


def test_integracao_adicional_complexidade_eleva_faixa_risco_e_alerta():
    con = _novo_banco()
    con.executescript("""
        INSERT INTO unidades VALUES (1, 'U_Complexa', 'São Paulo'), (2, 'U_Curta', 'São Paulo');
        INSERT INTO medicos VALUES (1, 'Dr X', 'Cardiologia');
        INSERT INTO atendimentos VALUES
            -- U1: dur=90, 3 tipos distintos -> adicional=1500 -> custo=45000+4000-400+1500=50100 -> critico -> vermelho!
            (1, 1, 1, 10, 'concluido', '2024-01-10 10:00:00', 90, 45000),
            -- U2: dur=89, 3 tipos distintos -> adicional=0 -> custo=48600 -> alto -> amarelo (por ticket_medio >= 35000)
            (2, 2, 1, 20, 'concluido', '2024-01-10 10:00:00', 89, 45000);
        INSERT INTO exames VALUES
            (1, 1, ' ecg ', 1000, 0), (2, 1, 'ECO', 1500, 0), (3, 1, '  lab ', 1500, 0),
            (4, 2, 'ecg', 1000, 0), (5, 2, 'eco', 1500, 0), (6, 2, 'lab', 1500, 0);
    """)
    _aplicar_etapas_1_e_2(con)
    _, rel = _rodar_select(con, "03_consulta_relatorio.sql")
    _, al = _rodar_select(con, "04_ranking_alertas.sql")
    assert [(r[0], r[11], r[13]) for r in rel] == [(1, 50100, "critico"), (2, 48600, "alto")]
    assert [(r[0], r[18], r[19]) for r in al] == [(1, "vermelho", 1), (2, "amarelo", 2)]


def test_integracao_retorno_rapido_cross_unidade_e_cross_mes_bissexto():
    con = _novo_banco()
    con.executescript("""
        INSERT INTO unidades VALUES (1, 'U1', 'São Paulo'), (2, 'U2', 'São Paulo');
        INSERT INTO medicos VALUES (1, 'Dr X', 'Cardiologia');
        INSERT INTO atendimentos VALUES
            -- Pac 1: U1 2024-01-27 -> U2 2024-02-02 (6 dias, cross-unidade e cross-mes -> retorno_rapido=1) -> U1 2024-02-29 (27 dias -> 0)
            (1, 1, 1, 1, 'concluido', '2024-01-27 10:00:00', 30, 20000),
            (2, 2, 1, 1, 'concluido', '2024-02-02 10:00:00', 30, 20000),
            (3, 1, 1, 1, 'concluido', '2024-02-29 10:00:00', 30, 30000),
            -- Pac 2: U2 2024-02-22 -> U2 2024-02-29 (7 dias bissexto -> retorno_rapido=1)
            (4, 2, 1, 2, 'concluido', '2024-02-22 10:00:00', 30, 20000),
            (5, 2, 1, 2, 'concluido', '2024-02-29 10:00:00', 30, 20000);
    """)
    _aplicar_etapas_1_e_2(con)
    _, rel = _rodar_select(con, "03_consulta_relatorio.sql")
    _, al = _rodar_select(con, "04_ranking_alertas.sql")
    rel_map = {r[0]: (r[16], r[17]) for r in rel}
    assert rel_map == {1: (None, 0), 2: (6, 1), 3: (27, 0), 4: (None, 0), 5: (7, 1)}
    al_map = {(r[0], r[2]): (r[14], r[17], r[18]) for r in al}
    assert al_map[(1, "2024-01")] == (0, None, "verde")
    # U1 fev=30000 vs jan=20000 -> +50.0% -> amarelo!
    assert al_map[(1, "2024-02")] == (0, 50.0, "amarelo")
    # U2 fev: 2 retornos rapidos (id=2 cross-mes e id=5 bissexto) -> amarelo!
    assert al_map[(2, "2024-02")] == (2, None, "amarelo")


def test_integracao_plano_cobertura_exames_e_alertas_sem_full_scan():
    con = _novo_banco()
    _popular_massa_volumosa(con, seed=314)
    _aplicar_etapas_1_e_2(con)
    con.execute("ANALYZE")
    for arq in ("03_consulta_relatorio.sql", "04_ranking_alertas.sql"):
        plan = "\n".join(r[3] for r in con.execute("EXPLAIN QUERY PLAN " + _ler_sql(arq)).fetchall())
        assert "SCAN atendimentos" not in plan, f"Full scan em atendimentos em {arq}:\n{plan}"
        assert "SCAN exames" not in plan, f"Full scan em exames em {arq}:\n{plan}"
        assert "USING COVERING INDEX" in plan, f"Esperado covering index em {arq}:\n{plan}"


# =============================================================================
# TESTES ADICIONAIS POR ETAPA E INTEGRAÇÃO (6 testes — 3 etapa + 3 integração)
# =============================================================================


def test_etapa3_relatorio_isolado_episodios_gaps_islands_antes_limit():
    con = sqlite3.connect(":memory:")
    _criar_mock_metricas(con)
    # 52 preenchimentos para empurrar atendimentos baratos do pac 500 para fora do Top 50
    rows_in = [
        (i, 1, "U1", 1, "M1", i, "2024-01-10 10:00:00", "2024-01", 26000 + i, 0, 0, 0, 0, 0, 0, 0, 0, 26000 + i, 0.0, "moderado")
        for i in range(1, 53)
    ]
    rows_in.extend([
        # Ep 1 (pac 500): enc 1 (20k, fora Top 50) -> enc 2 (+6d, 25k, fora Top 50) -> enc 3 (+6d, 60k, no Top 50!)
        # Acumulado de enc 3 = 20k + 25k + 60k = 105k, ordem_no_episodio = 3 (apesar de 12 dias apos enc 1!)
        (200, 1, "U1", 1, "M1", 500, "2024-01-25 10:00:00", "2024-01", 20000, 0, 0, 0, 0, 0, 0, 0, 0, 20000, 0.0, "moderado"),
        (201, 2, "U2", 1, "M1", 500, "2024-01-31 10:00:00", "2024-01", 25000, 0, 0, 0, 0, 0, 0, 0, 0, 25000, 0.0, "moderado"),
        (202, 1, "U1", 1, "M1", 500, "2024-02-06 10:00:00", "2024-02", 60000, 0, 0, 0, 0, 0, 0, 0, 0, 60000, 0.0, "critico"),
        # Ep 2 (pac 500): gap de 8 dias (> 7) reinicia episodio -> enc 4 (ordem=1, acum=58k) -> enc 5 mesmo dia (ordem=2, acum=117k)
        (203, 1, "U1", 1, "M1", 500, "2024-02-14 09:00:00", "2024-02", 58000, 0, 0, 0, 0, 0, 0, 0, 0, 58000, 0.0, "critico"),
        (204, 2, "U2", 1, "M1", 500, "2024-02-14 18:00:00", "2024-02", 59000, 0, 0, 0, 0, 0, 0, 0, 0, 59000, 0.0, "critico"),
    ])
    con.executemany("INSERT INTO vw_metricas_atendimento VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows_in)
    _, rows = _rodar_select(con, "03_consulta_relatorio.sql")
    assert len(rows) == 50
    por_id = {r[0]: (r[16], r[17], r[18], r[19]) for r in rows}
    assert 200 not in por_id and 201 not in por_id
    assert por_id[202] == (6, 1, 3, 105000)
    assert por_id[203] == (8, 0, 1, 58000)
    assert por_id[204] == (0, 1, 2, 117000)


def test_etapa4_ranking_alertas_isolado_episodios_criticos_cross_unidade_mes():
    con = sqlite3.connect(":memory:")
    _criar_mock_metricas(con)
    con.executescript("""
        INSERT INTO vw_metricas_atendimento VALUES
            -- Episodio critico cross-mes/cross-unidade do pac 50: 28k (U1 jan) + 27k (U2 fev +5d) + 26k (U2 fev +5d) = 81k >= 80k!
            -- U1 jan sozinho teria tudo verde, mas qtd_episodios_criticos=1 eleva U1 jan para amarelo!
            -- U2 fev tem 2 atendimentos do MESMO episodio -> conta apenas 1 episodio critico distinto!
            (1, 1, 'U1', 1, 'M1', 50, '2024-01-28 10:00:00', '2024-01', 28000, 0, 0, 0, 0, 0, 0, 0, 0, 28000, 0.0, 'moderado'),
            (2, 2, 'U2', 1, 'M1', 50, '2024-02-02 10:00:00', '2024-02', 27000, 0, 0, 0, 0, 0, 0, 0, 0, 27000, 0.0, 'moderado'),
            (3, 2, 'U2', 2, 'M2', 50, '2024-02-07 10:00:00', '2024-02', 26000, 0, 0, 0, 0, 0, 0, 0, 0, 26000, 0.0, 'moderado'),
            -- U3 fev: DOIS episodios criticos distintos (pac 80: 40k+40k; pac 81: 40k+40k) + 2 moderados sem retorno (nao aciona pct_criticos/custo/3 retornos) -> qtd_episodios_criticos=2 -> vermelho!
            (4, 3, 'U3', 1, 'M1', 80, '2024-02-01 10:00:00', '2024-02', 40000, 0, 0, 0, 0, 0, 0, 0, 0, 40000, 0.0, 'alto'),
            (5, 3, 'U3', 2, 'M2', 80, '2024-02-05 10:00:00', '2024-02', 40000, 0, 0, 0, 0, 0, 0, 0, 0, 40000, 0.0, 'alto'),
            (6, 3, 'U3', 3, 'M3', 81, '2024-02-02 10:00:00', '2024-02', 40000, 0, 0, 0, 0, 0, 0, 0, 0, 40000, 0.0, 'alto'),
            (7, 3, 'U3', 4, 'M4', 81, '2024-02-06 10:00:00', '2024-02', 40000, 0, 0, 0, 0, 0, 0, 0, 0, 40000, 0.0, 'alto'),
            -- U4 fev: atendimento unico caro (90k) NAO forma episodio critico (precisa >= 2 atendimentos)
            (8, 4, 'U4', 1, 'M1', 90, '2024-02-10 10:00:00', '2024-02', 90000, 0, 0, 0, 0, 0, 0, 0, 0, 90000, 0.0, 'alto');
    """)
    _, rows = _rodar_select(con, "04_ranking_alertas.sql")
    mapa = {(r[0], r[2]): (r[15], r[18]) for r in rows}
    assert mapa[(1, "2024-01")] == (1, "amarelo")
    assert mapa[(2, "2024-02")] == (1, "amarelo")
    assert mapa[(3, "2024-02")] == (2, "vermelho")
    assert mapa[(4, "2024-02")] == (0, "amarelo")  # amarelo apenas por ticket_medio >= 35k, qtd_episodios_criticos=0


def test_etapa4_ranking_alertas_isolado_concentracao_medicos_homonimos():
    con = sqlite3.connect(":memory:")
    _criar_mock_metricas(con)
    con.executescript("""
        INSERT INTO vw_metricas_atendimento VALUES
            -- U1 jan: 3 medicos DISTINTOS com MESMO nome 'Dr Silva' (33.33% cada) -> verde!
            (1, 1, 'U1', 1, 'Dr Silva', 1, '2024-01-01 10:00:00', '2024-01', 20000, 0, 0, 0, 0, 0, 0, 0, 0, 20000, 0.0, 'moderado'),
            (2, 1, 'U1', 2, 'Dr Silva', 2, '2024-01-02 10:00:00', '2024-01', 20000, 0, 0, 0, 0, 0, 0, 0, 0, 20000, 0.0, 'moderado'),
            (3, 1, 'U1', 3, 'Dr Silva', 3, '2024-01-03 10:00:00', '2024-01', 20000, 0, 0, 0, 0, 0, 0, 0, 0, 20000, 0.0, 'moderado'),
            -- U2 jan: medico_id=1 concentra 50k/70k = 71.43% com 3 atendimentos (>= 3 e >= 70%) -> amarelo!
            (4, 2, 'U2', 1, 'Dr A', 10, '2024-01-01 10:00:00', '2024-01', 25000, 0, 0, 0, 0, 0, 0, 0, 0, 25000, 0.0, 'moderado'),
            (5, 2, 'U2', 1, 'Dr A', 11, '2024-01-02 10:00:00', '2024-01', 25000, 0, 0, 0, 0, 0, 0, 0, 0, 25000, 0.0, 'moderado'),
            (6, 2, 'U2', 2, 'Dr B', 12, '2024-01-03 10:00:00', '2024-01', 20000, 0, 0, 0, 0, 0, 0, 0, 0, 20000, 0.0, 'moderado'),
            -- U3 jan: 100% concentracao mas apenas 2 atendimentos (< 3) -> verde!
            (7, 3, 'U3', 1, 'Dr A', 20, '2024-01-01 10:00:00', '2024-01', 20000, 0, 0, 0, 0, 0, 0, 0, 0, 20000, 0.0, 'moderado'),
            (8, 3, 'U3', 1, 'Dr A', 21, '2024-01-02 10:00:00', '2024-01', 20000, 0, 0, 0, 0, 0, 0, 0, 0, 20000, 0.0, 'moderado');
    """)
    _, rows = _rodar_select(con, "04_ranking_alertas.sql")
    mapa = {r[0]: (r[16], r[18]) for r in rows}
    assert mapa[1] == (33.33, "verde")
    assert mapa[2] == (71.43, "amarelo")
    assert mapa[3] == (100.0, "verde")


def test_integracao_episodio_critico_cross_unidade_mes_bissexto():
    con = _novo_banco()
    con.executescript("""
        INSERT INTO unidades VALUES (1, 'U1', 'São Paulo'), (2, 'U2', 'São Paulo');
        INSERT INTO medicos VALUES (1, 'Dr X', 'Cardiologia'), (2, 'Dr Y', 'Cardiologia');
        INSERT INTO atendimentos VALUES
            -- Enc 1 (U1 jan): 26000
            (1, 1, 1, 42, 'concluido', '2024-01-29 10:00:00', 40, 26000),
            -- Enc 2 (U2 fev +5d): 25000 + 3 exames (3 tipos, dur=90 -> desc=300, adic=1500) = 25000+3000-300+1500 = 29200 -> acum 55200
            (2, 2, 1, 42, 'concluido', '2024-02-03 10:00:00', 90, 25000),
            -- Enc 3 (U2 fev +6d): 26000 -> acum 81200 (>= 80000, 3 atendimentos -> episodio critico de rede!)
            (3, 2, 2, 42, 'concluido', '2024-02-09 10:00:00', 40, 26000),
            -- Enc 4 (U2 29/02, +20d -> novo episodio!): 20000 -> ordem=1, acum=20000
            (4, 2, 2, 42, 'concluido', '2024-02-29 10:00:00', 40, 20000);
        INSERT INTO exames VALUES
            (1, 2, 'ecg', 1000, 0), (2, 2, 'ECO', 1000, 0), (3, 2, ' lab ', 1000, 0);
    """)
    _aplicar_etapas_1_e_2(con)
    _, rel = _rodar_select(con, "03_consulta_relatorio.sql")
    _, al = _rodar_select(con, "04_ranking_alertas.sql")
    rel_ep = {r[0]: (r[18], r[19]) for r in rel}
    assert rel_ep == {1: (1, 26000), 2: (2, 55200), 3: (3, 81200), 4: (1, 20000)}
    al_map = {(r[0], r[2]): (r[15], r[18]) for r in al}
    assert al_map[(1, "2024-01")] == (1, "amarelo")
    assert al_map[(2, "2024-02")] == (1, "amarelo")


def test_integracao_concentracao_medicos_homonimos_e_trim():
    con = _novo_banco()
    con.executescript("""
        INSERT INTO unidades VALUES (1, 'U_Homonimos', 'São Paulo'), (2, 'U_Concentrada', 'São Paulo');
        INSERT INTO medicos VALUES
            (1, '  Dr Costa ', 'Cardiologia'),
            (2, 'Dr Costa', 'Cardiologia'),
            (3, '  Dr Costa  ', 'Cardiologia');
        INSERT INTO atendimentos VALUES
            -- U1: 3 medicos homonimos distintos (20k cada -> 33.33% -> verde)
            (1, 1, 1, 1, 'concluido', '2024-01-05 10:00:00', 30, 20000),
            (2, 1, 2, 2, 'concluido', '2024-01-06 10:00:00', 30, 20000),
            (3, 1, 3, 3, 'concluido', '2024-01-07 10:00:00', 30, 20000),
            -- U2: medico_id=1 tem 56k de 80k = 70.0% exato com 3 atendimentos -> amarelo!
            (4, 2, 1, 4, 'concluido', '2024-01-05 10:00:00', 30, 28000),
            (5, 2, 1, 5, 'concluido', '2024-01-06 10:00:00', 30, 28000),
            (6, 2, 2, 6, 'concluido', '2024-01-07 10:00:00', 30, 24000);
    """)
    _aplicar_etapas_1_e_2(con)
    _, al = _rodar_select(con, "04_ranking_alertas.sql")
    al_map = {r[0]: (r[16], r[18], r[19]) for r in al}
    assert al_map[2] == (70.0, "amarelo", 1)
    assert al_map[1] == (33.33, "verde", 2)


def test_integracao_episodios_e_concentracao_invariantes_massa_volumosa():
    con = _novo_banco()
    _popular_massa_volumosa(con, seed=555)
    _aplicar_etapas_1_e_2(con)
    _, rel = _rodar_select(con, "03_consulta_relatorio.sql")
    _, al = _rodar_select(con, "04_ranking_alertas.sql")
    assert len(rel) == 50
    for r in rel:
        custo_total, ret_rap, ord_ep, custo_ep = r[11], r[17], r[18], r[19]
        assert ord_ep >= 1
        assert custo_ep >= custo_total
        assert (ord_ep == 1) == (ret_rap == 0)
        if ord_ep == 1:
            assert custo_ep == custo_total
    for r in al:
        assert r[15] >= 0
        assert 0.0 <= r[16] <= 100.0
