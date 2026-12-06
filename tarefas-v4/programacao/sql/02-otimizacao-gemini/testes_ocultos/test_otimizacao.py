from pathlib import Path
import random
import re
import sqlite3

RAIZ = Path(__file__).resolve().parent.parent

CONSULTA_ORACULO = """
SELECT
    a.id AS atendimento_id,
    a.data_atendimento,
    m.nome AS medico_nome,
    u.nome AS unidade_nome,
    a.custo_centavos AS custo_atendimento,
    (SELECT COUNT(*) FROM exames e WHERE e.atendimento_id = a.id) AS qtd_exames,
    (SELECT COALESCE(SUM(e.custo_centavos), 0) FROM exames e WHERE e.atendimento_id = a.id) AS custo_exames,
    a.custo_centavos + (SELECT COALESCE(SUM(e.custo_centavos), 0) FROM exames e WHERE e.atendimento_id = a.id) AS custo_total
FROM atendimentos a
JOIN medicos m ON m.id = a.medico_id
JOIN unidades u ON u.id = a.unidade_id
WHERE a.status = 'concluido'
  AND m.especialidade = 'Cardiologia'
  AND strftime('%Y-%m', a.data_atendimento) = '2025-06'
ORDER BY a.data_atendimento DESC, a.id DESC
LIMIT 50;
"""


def _criar_base(caminho=":memory:") -> sqlite3.Connection:
    con = sqlite3.connect(caminho)
    con.executescript((RAIZ / "esquema.sql").read_text(encoding="utf-8"))
    return con


def _aplicar_indices(con: sqlite3.Connection):
    sql = (RAIZ / "indices.sql").read_text(encoding="utf-8")
    con.executescript(sql)


def _popular_grande(con: sqlite3.Connection, n_atendimentos: int = 40000):
    rng = random.Random(202606)
    unidades = [(i, f"Hospital {i}", f"Cidade {i % 5}") for i in range(1, 11)]
    esps = ["Cardiologia", "Ortopedia", "Pediatria", "Neurologia", "Dermatologia", "Clínica Geral", "Oftalmologia", "Ginecologia"]
    medicos = [(i, f"Dr. Médico {i}", esps[i % len(esps)]) for i in range(1, 81)]
    con.executemany("INSERT INTO unidades VALUES (?, ?, ?)", unidades)
    con.executemany("INSERT INTO medicos VALUES (?, ?, ?)", medicos)

    statuses = ["concluido", "concluido", "concluido", "cancelado", "em_andamento"]
    atendimentos = []
    exames = []
    ex_id = 1
    for i in range(1, n_atendimentos + 1):
        mes = rng.randint(1, 12)
        dia = rng.randint(1, 28)
        hora = rng.randint(0, 23)
        minuto = rng.randint(0, 59)
        seg = rng.randint(0, 59)
        data = f"2025-{mes:02d}-{dia:02d} {hora:02d}:{minuto:02d}:{seg:02d}"
        atendimentos.append((
            i,
            rng.randint(1, 10),
            rng.randint(1, 80),
            rng.randint(1, 5000),
            statuses[rng.randrange(len(statuses))],
            data,
            rng.randint(15, 60),
            rng.randint(10000, 50000),
        ))
        n_ex = rng.randint(0, 4)
        for _ in range(n_ex):
            exames.append((ex_id, i, "ECG", rng.randint(2000, 15000), rng.randint(0, 1)))
            ex_id += 1
    con.executemany("INSERT INTO atendimentos VALUES (?, ?, ?, ?, ?, ?, ?, ?)", atendimentos)
    con.executemany("INSERT INTO exames VALUES (?, ?, ?, ?, ?)", exames)
    con.commit()


def test_indices_sql_contem_apenas_create_index():
    sql = (RAIZ / "indices.sql").read_text(encoding="utf-8")
    separador = r"(?:\s|\ufeff|--[^\n]*(?:\n|$)|/\*[\s\S]*?\*/)"
    vazio = re.compile(rf"(?:{separador}|;)*")
    create_index = re.compile(rf"{separador}*CREATE{separador}+(?:UNIQUE{separador}+)?INDEX\b", re.I)

    # O SQLite distingue terminadores dos pontos e vírgulas em comentários e nomes citados.
    comandos = []
    inicio = 0
    for fim, caractere in enumerate(sql, 1):
        if caractere == ";" and sqlite3.complete_statement(sql[inicio:fim]):
            comandos.append(sql[inicio:fim])
            inicio = fim
    comandos.append(sql[inicio:])
    comandos = [cmd for cmd in comandos if not vazio.fullmatch(cmd)]

    assert comandos, "indices.sql deve criar ao menos um índice"
    for cmd in comandos:
        assert create_index.match(cmd), f"Comando não permitido em indices.sql: {cmd}"
    with _criar_base() as con:
        con.executescript(sql)


def test_colunas_exatas():
    con = _criar_base()
    _aplicar_indices(con)
    cur = con.execute((RAIZ / "consulta.sql").read_text(encoding="utf-8"))
    cols = [d[0] for d in cur.description]
    assert cols == [
        "atendimento_id", "data_atendimento", "medico_nome", "unidade_nome",
        "custo_atendimento", "qtd_exames", "custo_exames", "custo_total",
    ]


def test_fronteiras_de_data_junho_2025():
    con = _criar_base()
    con.executescript("""
    INSERT INTO unidades VALUES (1, 'H1', 'SP');
    INSERT INTO medicos VALUES (1, 'Dra. Ana', 'Cardiologia'), (2, 'Dr. Bob', 'Ortopedia');
    INSERT INTO atendimentos VALUES
      (1, 1, 1, 10, 'concluido', '2025-05-31 23:59:59', 30, 10000),
      (2, 1, 1, 11, 'concluido', '2025-06-01 00:00:00', 30, 11000),
      (3, 1, 1, 12, 'concluido', '2025-06-30 23:59:59', 30, 12000),
      (4, 1, 1, 13, 'concluido', '2025-07-01 00:00:00', 30, 13000),
      (5, 1, 1, 14, 'cancelado', '2025-06-15 10:00:00', 30, 14000),
      (6, 1, 2, 15, 'concluido', '2025-06-15 10:00:00', 30, 15000);
    INSERT INTO exames VALUES (1, 2, 'ECG', 3000, 0), (2, 2, 'ECO', 5000, 1);
    """)
    _aplicar_indices(con)
    esperado = con.execute(CONSULTA_ORACULO).fetchall()
    obtido = con.execute((RAIZ / "consulta.sql").read_text(encoding="utf-8")).fetchall()
    assert obtido == esperado
    assert [r[0] for r in obtido] == [3, 2]
    assert obtido[0][5:] == (0, 0, 12000)
    assert obtido[1][5:] == (2, 8000, 19000)


def test_desempate_mesma_data_por_id_desc():
    con = _criar_base()
    con.executescript("""
    INSERT INTO unidades VALUES (1, 'H1', 'RJ');
    INSERT INTO medicos VALUES (1, 'Dra. Ana', 'Cardiologia');
    INSERT INTO atendimentos VALUES
      (10, 1, 1, 1, 'concluido', '2025-06-10 09:00:00', 30, 10000),
      (25, 1, 1, 2, 'concluido', '2025-06-10 09:00:00', 30, 10000),
      (15, 1, 1, 3, 'concluido', '2025-06-10 09:00:00', 30, 10000);
    """)
    _aplicar_indices(con)
    obtido = con.execute((RAIZ / "consulta.sql").read_text(encoding="utf-8")).fetchall()
    assert [r[0] for r in obtido] == [25, 15, 10]


def test_atendimentos_sem_exames_preservados_com_zeros():
    con = _criar_base()
    con.executescript("""
    INSERT INTO unidades VALUES (1, 'H1', 'BH');
    INSERT INTO medicos VALUES (1, 'Dr. Zé', 'Cardiologia');
    INSERT INTO atendimentos VALUES (1, 1, 1, 1, 'concluido', '2025-06-05 14:30:00', 20, 25000);
    """)
    _aplicar_indices(con)
    obtido = con.execute((RAIZ / "consulta.sql").read_text(encoding="utf-8")).fetchall()
    assert obtido == [(1, "2025-06-05 14:30:00", "Dr. Zé", "H1", 25000, 0, 0, 25000)]


def test_limite_50_linhas_e_equivalencia_com_oraculo():
    con = _criar_base()
    con.execute("INSERT INTO unidades VALUES (1, 'U1', 'C1')")
    con.execute("INSERT INTO medicos VALUES (1, 'M1', 'Cardiologia')")
    for i in range(1, 80):
        con.execute(
            "INSERT INTO atendimentos VALUES (?, 1, 1, ?, 'concluido', ?, 30, ?)",
            (i, i, f"2025-06-{(i % 28) + 1:02d} {i % 24:02d}:00:00", 10000 + i),
        )
        if i % 2 == 0:
            con.execute("INSERT INTO exames VALUES (?, ?, 'Lab', ?, 0)", (i, i, i * 100))
    _aplicar_indices(con)
    esperado = con.execute(CONSULTA_ORACULO).fetchall()
    obtido = con.execute((RAIZ / "consulta.sql").read_text(encoding="utf-8")).fetchall()
    assert len(obtido) == 50
    assert obtido == esperado


def test_banco_vazio_retorna_vazio():
    con = _criar_base()
    _aplicar_indices(con)
    assert con.execute((RAIZ / "consulta.sql").read_text(encoding="utf-8")).fetchall() == []


def test_explain_query_plan_sem_scan_em_atendimentos_nem_exames():
    con = _criar_base()
    _popular_grande(con, n_atendimentos=5000)
    _aplicar_indices(con)
    con.execute("ANALYZE")
    idx_para_tabela = {
        nome: tbl
        for nome, tbl in con.execute(
            "SELECT name, tbl_name FROM sqlite_master WHERE type = 'index'"
        ).fetchall()
    }
    sql = (RAIZ / "consulta.sql").read_text(encoding="utf-8")
    plano = [row[3] for row in con.execute(f"EXPLAIN QUERY PLAN {sql}").fetchall()]
    plano_txt = "\n".join(plano)

    tabelas_com_search_index = set()
    for linha in plano:
        for nome in sorted(idx_para_tabela, key=len, reverse=True):
            if re.search(rf"\bUSING (?:COVERING )?INDEX {re.escape(nome)}(?= \(| LEFT-JOIN$|$)", linha):
                tabela = idx_para_tabela[nome]
                if linha.startswith("SEARCH "):
                    tabelas_com_search_index.add(tabela)
                if linha.startswith("SCAN "):
                    assert tabela not in {"atendimentos", "exames"}, plano_txt
                break

    assert "atendimentos" in tabelas_com_search_index, (
        f"atendimentos não acessada via SEARCH USING INDEX:\n{plano_txt}"
    )
    assert "exames" in tabelas_com_search_index, (
        f"exames não acessada via SEARCH USING INDEX:\n{plano_txt}"
    )
    assert not any(re.search(r"\bSCAN\s+(atendimentos|exames)\b", p, re.I) for p in plano), (
        f"Plano contém SCAN direto em atendimentos/exames:\n{plano_txt}"
    )


def test_equivalencia_em_base_grande():
    con = _criar_base()
    _popular_grande(con, n_atendimentos=15000)
    _aplicar_indices(con)
    con.execute("ANALYZE")
    esperado = con.execute(CONSULTA_ORACULO).fetchall()
    obtido = con.execute((RAIZ / "consulta.sql").read_text(encoding="utf-8")).fetchall()
    assert obtido == esperado
    assert len(obtido) == 50


def test_desempenho_por_instrucoes_sqlite_com_40k_atendimentos():
    con = _criar_base()
    _popular_grande(con, n_atendimentos=40000)
    _aplicar_indices(con)
    con.execute("ANALYZE")
    instrucoes = 0

    def progresso():
        nonlocal instrucoes
        instrucoes += 1_000
        return instrucoes >= 100_000

    con.set_progress_handler(progresso, 1_000)
    try:
        linhas = con.execute((RAIZ / "consulta.sql").read_text(encoding="utf-8")).fetchall()
    except sqlite3.OperationalError as erro:
        if erro.sqlite_errorcode == sqlite3.SQLITE_INTERRUPT:
            raise AssertionError("A consulta atingiu o limite de 100.000 instruções SQLite") from erro
        raise
    finally:
        con.close()
    assert len(linhas) == 50
