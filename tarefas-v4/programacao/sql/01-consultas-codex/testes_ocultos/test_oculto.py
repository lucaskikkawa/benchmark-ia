import sqlite3
from contextlib import closing
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def consultar(pedidos=(), itens=(), clientes=((1, 'Ana'), (2, 'Bia'), (3, 'Cris'))):
    with closing(sqlite3.connect(':memory:')) as db:
        db.executescript("""
            CREATE TABLE clientes (id INTEGER PRIMARY KEY, nome TEXT NOT NULL);
            CREATE TABLE pedidos (id INTEGER PRIMARY KEY, cliente_id INTEGER NOT NULL REFERENCES clientes(id),
                                  criado_em TEXT NOT NULL, status TEXT NOT NULL);
            CREATE TABLE itens_pedido (pedido_id INTEGER NOT NULL REFERENCES pedidos(id),
                                       quantidade INTEGER NOT NULL, preco_centavos INTEGER NOT NULL);
        """)
        db.executemany('INSERT INTO clientes VALUES (?, ?)', clientes)
        db.executemany('INSERT INTO pedidos VALUES (?, ?, ?, ?)', pedidos)
        db.executemany('INSERT INTO itens_pedido VALUES (?, ?, ?)', itens)
        cursor = db.execute((ROOT / 'relatorio.sql').read_text(encoding='utf-8'))
        return cursor.fetchall(), [coluna[0] for coluna in cursor.description]


def test_layout_das_colunas():
    assert consultar()[1] == ['mes', 'cliente_id', 'nome', 'pedidos_pagos', 'total_centavos', 'posicao']


def test_banco_sem_pedidos():
    assert consultar()[0] == []


def test_filtra_status_antes_de_somar():
    assert consultar([(1, 1, '2026-02-03', 'pago'), (2, 1, '2026-02-03', 'cancelado'),
                      (3, 2, '2026-02-03', 'pendente')],
                     [(1, 2, 5), (2, 1, 400), (3, 1, 900)])[0] == [('2026-02', 1, 'Ana', 1, 10, 1)]


def test_varios_itens_nao_duplicam_pedido():
    assert consultar([(1, 1, '2026-02-03', 'pago'), (2, 1, '2026-02-04', 'pago')],
                     [(1, 3, 8), (1, 1, 9), (2, 2, 10)])[0] == [('2026-02', 1, 'Ana', 2, 53, 1)]


def test_pago_sem_itens_conta_com_receita_zero():
    assert consultar([(1, 2, '2026-02-03', 'pago')])[0] == [('2026-02', 2, 'Bia', 1, 0, 1)]


def test_posicao_densa_e_desempate_na_saida():
    assert consultar([(8, 2, '2026-02-01', 'pago'), (9, 3, '2026-02-01', 'pago'),
                      (7, 1, '2026-02-01', 'pago')],
                     [(7, 3, 20), (8, 2, 30), (9, 1, 55)])[0] == [
        ('2026-02', 1, 'Ana', 1, 60, 1), ('2026-02', 2, 'Bia', 1, 60, 1), ('2026-02', 3, 'Cris', 1, 55, 2)
    ]


def test_reinicia_posicao_a_cada_mes():
    assert consultar([(1, 1, '2026-01-31', 'pago'), (2, 2, '2026-01-01', 'pago'),
                      (3, 2, '2026-02-01', 'pago'), (4, 1, '2026-02-28', 'pago')],
                     [(1, 1, 100), (2, 1, 10), (3, 1, 50), (4, 1, 2)])[0] == [
        ('2026-01', 1, 'Ana', 1, 100, 1), ('2026-01', 2, 'Bia', 1, 10, 2),
        ('2026-02', 2, 'Bia', 1, 50, 1), ('2026-02', 1, 'Ana', 1, 2, 2)
    ]


def test_mes_inclui_ano():
    assert consultar([(1, 1, '2025-02-01', 'pago'), (2, 1, '2026-02-01', 'pago')])[0] == [
        ('2025-02', 1, 'Ana', 1, 0, 1), ('2026-02', 1, 'Ana', 1, 0, 1)
    ]


def test_clientes_homonimos():
    assert consultar([(1, 1, '2026-02-03', 'pago'), (2, 2, '2026-02-03', 'pago')],
                     clientes=[(1, 'Ana'), (2, 'Ana')])[0] == [
        ('2026-02', 1, 'Ana', 1, 0, 1), ('2026-02', 2, 'Ana', 1, 0, 1)
    ]


def test_agrega_pedidos_com_e_sem_itens():
    assert consultar([(1, 1, '2026-02-03', 'pago'), (2, 1, '2026-02-03', 'pago')],
                     [(1, 2, 13)])[0] == [('2026-02', 1, 'Ana', 2, 26, 1)]
