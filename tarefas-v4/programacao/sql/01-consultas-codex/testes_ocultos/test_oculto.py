import sqlite3
from contextlib import closing
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def consultar(pedidos=(), itens=(), clientes=((1, 'Ana'), (2, 'Bia'), (3, 'Cris')), ajustes=(), saida="relatorio.sql"):
    with closing(sqlite3.connect(':memory:')) as db:
        db.executescript("""
            CREATE TABLE clientes (id INTEGER PRIMARY KEY, nome TEXT NOT NULL);
            CREATE TABLE pedidos (id INTEGER PRIMARY KEY, cliente_id INTEGER NOT NULL REFERENCES clientes(id),
                                  criado_em TEXT NOT NULL, status TEXT NOT NULL);
            CREATE TABLE itens_pedido (pedido_id INTEGER NOT NULL REFERENCES pedidos(id),
                                       quantidade INTEGER NOT NULL, preco_centavos INTEGER NOT NULL);
            CREATE TABLE ajustes_pedido (pedido_id INTEGER NOT NULL REFERENCES pedidos(id),
                                         tipo TEXT NOT NULL, centavos INTEGER NOT NULL);
        """)
        db.executemany('INSERT INTO ajustes_pedido VALUES (?, ?, ?)', ajustes)
        db.executemany('INSERT INTO clientes VALUES (?, ?)', clientes)
        db.executemany('INSERT INTO pedidos VALUES (?, ?, ?, ?)', pedidos)
        db.executemany('INSERT INTO itens_pedido VALUES (?, ?, ?)', itens)
        db.executescript(sql('receitas.sql'))
        db.executescript(sql('mensal.sql'))
        cursor = db.execute(sql(saida))
        return cursor.fetchall(), [coluna[0] for coluna in cursor.description]


def test_integracao_layout_das_colunas():
    assert consultar()[1] == ['mes', 'cliente_id', 'nome', 'pedidos_pagos', 'total_centavos', 'posicao']


def test_integracao_banco_sem_pedidos():
    assert consultar()[0] == []


def test_integracao_filtra_status_antes_de_somar():
    assert consultar([(1, 1, '2026-02-03', 'pago'), (2, 1, '2026-02-03', 'cancelado'),
                      (3, 2, '2026-02-03', 'pendente')],
                     [(1, 2, 5), (2, 1, 400), (3, 1, 900)])[0] == [('2026-02', 1, 'Ana', 1, 10, 1)]


def test_integracao_posicao_densa_e_desempate_na_saida():
    assert consultar([(8, 2, '2026-02-01', 'pago'), (9, 3, '2026-02-01', 'pago'),
                      (7, 1, '2026-02-01', 'pago')],
                     [(7, 3, 20), (8, 2, 30), (9, 1, 55)])[0] == [
        ('2026-02', 1, 'Ana', 1, 60, 1), ('2026-02', 2, 'Bia', 1, 60, 1), ('2026-02', 3, 'Cris', 1, 55, 2)
    ]


def test_integracao_reinicia_posicao_a_cada_mes():
    assert consultar([(1, 1, '2026-01-31', 'pago'), (2, 2, '2026-01-01', 'pago'),
                      (3, 2, '2026-02-01', 'pago'), (4, 1, '2026-02-28', 'pago')],
                     [(1, 1, 100), (2, 1, 10), (3, 1, 50), (4, 1, 2)])[0] == [
        ('2026-01', 1, 'Ana', 1, 100, 1), ('2026-01', 2, 'Bia', 1, 10, 2),
        ('2026-02', 2, 'Bia', 1, 50, 1), ('2026-02', 1, 'Ana', 1, 2, 2)
    ]


def test_integracao_repeticoes_e_joins_nao_multiplicam_valores():
    linhas, _ = consultar([(1, 1, '2024-02-03', 'pago')], [(1, 2, 15), (1, 2, 15)],
                         ajustes=[(1, 'desconto', 7), (1, 'desconto', 7), (1, 'frete', 8)])
    assert linhas == [('2024-02', 1, 'Ana', 1, 54, 1)]


def test_integracao_desconto_igual_ou_maior_que_itens_elimina_frete():
    pedidos = [(i, i, '2024-02-03', 'pago') for i in (1, 2, 3)]
    linhas, _ = consultar(pedidos, [(1, 1, 70), (2, 1, 70)],
                         ajustes=[(1, 'desconto', 70), (2, 'desconto', 71)]
                                 + [(i, 'frete', 30) for i in (1, 2, 3)])
    assert [(l[4], l[5]) for l in linhas] == [(0, 1)] * 3


def test_integracao_estorno_inclui_frete_e_piso_e_por_pedido():
    linhas, _ = consultar([(1, 1, '2024-02-11', 'pago'), (2, 1, '2024-02-12', 'pago')],
                         [(1, 1, 70), (2, 2, 30)],
                         ajustes=[(1, 'frete', 40), (1, 'estorno', 90), (2, 'estorno', 900)])
    assert linhas == [('2024-02', 1, 'Ana', 2, 20, 1)]



def test_integracao_receita_inteira_acima_de_2_elevado_a_53():
    n = 2**60
    linhas, _ = consultar([(1, 1, '2024-02-01', 'pago'), (2, 2, '2024-02-01', 'pago')],
                         [(1, 1, n), (2, 1, n)],
                         ajustes=[(2, 'frete', 2), (2, 'estorno', 1)])
    assert [(l[1], l[4], l[5]) for l in linhas] == [(2, n + 1, 1), (1, n, 2)]


def sql(nome):
    return (ROOT / nome).read_text(encoding='utf-8')


def etapa(esquema, scripts, consulta):
    with closing(sqlite3.connect(':memory:')) as db:
        db.executescript(esquema)
        for script in scripts:
            db.executescript(sql(script))
        cursor = db.execute(consulta)
        chaves = [coluna[0] for coluna in cursor.description]
        return [dict(zip(chaves, linha)) for linha in cursor]


BASE = """
CREATE TABLE pedidos(id INTEGER, cliente_id INTEGER, criado_em TEXT, status TEXT);
CREATE TABLE itens_pedido(pedido_id INTEGER, quantidade INTEGER, preco_centavos INTEGER);
CREATE TABLE ajustes_pedido(pedido_id INTEGER, tipo TEXT, centavos INTEGER);
"""
PRONTA = """
CREATE TABLE receitas_pedido(pedido_id INTEGER, cliente_id INTEGER, mes TEXT,
    bruto INTEGER, desconto INTEGER, frete INTEGER, estorno INTEGER, liquido INTEGER);
"""
MENSAL = """
CREATE TABLE classificacao_mensal(mes TEXT, cliente_id INTEGER, pedidos_pagos INTEGER,
    total_centavos INTEGER, pedidos_zerados INTEGER, posicao INTEGER,
    total_anterior INTEGER, posicao_anterior INTEGER);
"""


def pedidos_etapa(carga, consulta="SELECT * FROM receitas_pedido ORDER BY pedido_id"):
    return etapa(BASE + carga, ['receitas.sql'], consulta)


def meses_etapa(carga):
    return etapa(PRONTA + carga, ['mensal.sql'],
                 "SELECT * FROM classificacao_mensal ORDER BY mes, cliente_id")


def auditoria_etapa(carga):
    return etapa(PRONTA + MENSAL + carga, [], sql('auditoria.sql'))


def test_integracao_auditoria_mostra_virada_e_ajustes_efetivos():
    linhas, colunas = consultar(
        [(1,1,'2025-12-30','pago'),(2,1,'2026-01-03','pago'),(3,2,'2026-01-04','pago')],
        [(1,1,50),(2,1,100),(3,1,35)],
        ajustes=[(2,'desconto',10),(2,'frete',10),(2,'estorno',10),(3,'desconto',80)],
        saida='auditoria.sql')
    linhas = [dict(zip(colunas, linha)) for linha in linhas]
    jan, ana, bia = linhas[-3:]
    assert (jan['nivel'], jan['clientes'], jan['liquido'], jan['altas'], jan['sem_historico']) == ('mes',2,90,1,1)
    assert (ana['total_anterior'],ana['variacao'],ana['ganho_posicoes'],ana['tendencia']) == (50,40,0,'alta')
    assert (bia['desconto'],bia['pedidos_zerados'],bia['tendencia']) == (35,1,'sem_historico')


def test_etapa_itens_e_ajustes_nao_fazem_produto_cartesiano():
    linhas = pedidos_etapa("""
    INSERT INTO pedidos VALUES (5,1,'2026-02-01','pago');
    INSERT INTO itens_pedido VALUES (5,2,10),(5,1,20);
    INSERT INTO ajustes_pedido VALUES (5,'desconto',2),(5,'desconto',2),(5,'frete',9),(5,'FRETE',90);
    """)
    assert linhas == [dict(pedido_id=5, cliente_id=1, mes='2026-02',
        bruto=40, desconto=4, frete=9, estorno=0, liquido=45)]


def test_etapa_sem_itens_ignora_ajustes_e_status_literal():
    linhas = pedidos_etapa("""
    INSERT INTO pedidos VALUES (1,1,'2026-12-01','pago'),(2,1,'2026-12-02','PAGO');
    INSERT INTO ajustes_pedido VALUES (1,'desconto',9),(1,'frete',8),(1,'estorno',7);
    """)
    assert linhas == [dict(pedido_id=1, cliente_id=1, mes='2026-12',
        bruto=0, desconto=0, frete=0, estorno=0, liquido=0)]


def test_etapa_estorno_limitado_apos_o_frete():
    linhas = pedidos_etapa("""
    INSERT INTO pedidos VALUES (1,1,'2026-12-01','pago');
    INSERT INTO itens_pedido VALUES (1,1,50);
    INSERT INTO ajustes_pedido VALUES (1,'desconto',9),(1,'frete',8),(1,'estorno',100);
    """)
    assert [(x['desconto'],x['frete'],x['estorno'],x['liquido']) for x in linhas] == [(9,8,49,0)]


def test_etapa_mensal_classifica_empates_dados_prontos():
    linhas = meses_etapa("""
    INSERT INTO receitas_pedido VALUES
     (1,1,'2025-10',10,0,0,0,10),(2,1,'2025-10',0,0,0,0,0),
     (3,2,'2025-10',10,0,0,0,10),(4,3,'2025-10',1,0,0,0,1);
    """)
    assert [(x['pedidos_pagos'],x['pedidos_zerados'],x['posicao']) for x in linhas] == [(2,1,1),(1,0,1),(1,0,2)]


def test_etapa_mensal_rejeita_historico_com_lacuna():
    linhas = meses_etapa("""
    INSERT INTO receitas_pedido VALUES
     (1,1,'2025-10',10,0,0,0,10),(2,1,'2025-12',9,0,0,0,9),(3,1,'2026-01',0,0,0,0,0);
    """)
    assert [(x['total_anterior'],x['posicao_anterior']) for x in linhas] == [(None,None),(None,None),(9,1)]


def test_etapa_mensal_historico_separado_por_cliente():
    linhas = meses_etapa("""
    INSERT INTO receitas_pedido VALUES
     (1,1,'2025-10',10,0,0,0,10),(2,2,'2025-11',10,0,0,0,10);
    """)
    assert [x['total_anterior'] for x in linhas] == [None,None]


def test_etapa_relatorio_apenas_junta_nome_e_ordena():
    linhas = etapa(MENSAL + """
    CREATE TABLE clientes(id INTEGER,nome TEXT);
    INSERT INTO clientes VALUES (8,'Ana'),(2,'Ana');
    INSERT INTO classificacao_mensal VALUES
     ('2026-01',8,5,30,0,1,NULL,NULL),('2026-01',2,2,30,0,1,NULL,NULL);
    """, [], sql('relatorio.sql'))
    assert [(x['cliente_id'],x['nome'],x['pedidos_pagos']) for x in linhas] == [(2,'Ana',2),(8,'Ana',5)]


def test_etapa_auditoria_consume_views_fixas_e_ordena_total():
    linhas = auditoria_etapa("""
    INSERT INTO receitas_pedido VALUES
      (1,1,'2026-02',30,10,5,0,25),(2,2,'2026-02',20,0,0,0,20);
    INSERT INTO classificacao_mensal VALUES
      ('2026-02',1,1,25,0,1,30,2),('2026-02',2,1,20,0,2,20,1);
    """)
    mensal, um, dois = linhas
    assert (mensal['cliente_id'],mensal['tendencia'],mensal['clientes'],mensal['liquido']) == (None,None,2,45)
    assert (mensal['quedas'],mensal['estaveis'],mensal['ganho_posicoes']) == (1,1,None)
    assert (um['variacao'],um['ganho_posicoes'],dois['variacao'],dois['ganho_posicoes']) == (-5,1,0,-1)


def test_etapa_auditoria_vazia_sem_total_artificial():
    assert auditoria_etapa('') == []
