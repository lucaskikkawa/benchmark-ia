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
    valores = dict(centro='sul', inicio='2026-02-10', fim='2026-02-11', limite=20,
                   situacao=None, peso_minimo=None, cursor_hora=None, cursor_id=None, peso_maximo=None, cursor_sentido=None, ate_id=None, auditar_excluidos=None)
    valores.update(parametros)
    preparados = preparar(**valores)
    return banco.execute(('EXPLAIN QUERY PLAN ' if plano else '') + sql('buscar.sql'), preparados).fetchall()


def test_integracao_limites_inclusivos_e_exclusao_dos_dias_vizinhos(banco):
    assert consultar(banco) == [
        (13, '2026-02-11T23:59:59', 200),
        (12, '2026-02-10T08:00:00', 700),
        (11, '2026-02-10T08:00:00', 600),
        (10, '2026-02-10T00:00:00', 900),
    ]


def test_integracao_limite_e_desempate(banco):
    assert [linha[0] for linha in consultar(banco, fim='2026-02-10', limite=1)] == [12]



def test_integracao_intervalo_invertido(banco):
    assert consultar(banco, inicio='2026-02-11', fim='2026-02-10') == []



def test_integracao_ultimo_dia_representavel(banco):
    assert consultar(banco, inicio='9999-12-31', fim='9999-12-31') == [(18, '9999-12-31T23:59:59', 400)]


def test_integracao_plano_busca_centro_e_ambos_os_limites_no_indice(banco):
    detalhes = [linha[-1].lower() for linha in consultar(banco, plano=True)]
    assert any(
        'search ' in d and 'index ' in d and ('centro=?' in d or '<expr>=?' in d)
        and 'ocorrido_em>?' in d and 'ocorrido_em<?' in d
        for d in detalhes
    ), detalhes


def test_integracao_peso_minimo_inclusivo_antes_do_limite(banco):
    assert [r[0] for r in consultar(banco, peso_minimo=700, limite=1)] == [12]



def test_integracao_cursor_exclusivo_no_empate_e_campos_nulos(banco):
    hora = '2026-02-10T08:00:00'
    assert [r[0] for r in consultar(banco, cursor_hora=hora, cursor_id=12, peso_minimo=600)] == [11, 10]
    for argumentos in ({'cursor_hora': hora}, {'cursor_id': 12}):
        assert consultar(banco, **argumentos) == consultar(banco)



def test_integracao_indices_reaplicaveis_e_plano_com_filtros_ativos(banco):
    banco.executescript((ROOT / 'indices.sql').read_text(encoding='utf-8'))
    linhas = consultar(banco, plano=True, situacao='devolvido', peso_minimo=300,
                      cursor_hora='2026-02-11T12:30:00', cursor_id=10, limite=10)
    detalhes = [linha[-1].lower().replace(' ', '') for linha in linhas]
    assert any('search' in d and 'index' in d and ('centro=?' in d or '<expr>=?' in d)
               and 'ocorrido_em>?' in d and 'ocorrido_em<?' in d for d in detalhes)
    assert all('tempb-tree' not in d for d in detalhes)


def test_integracao_paginacao_com_seed_preserva_ordem_e_todos_os_filtros(banco):
    from random import Random
    rng = Random(402)
    dados = [(i, rng.choice(('Sul', 'sUL', 'Norte')), rng.choice(('devolvido', 'entregue', 'previsto')),
              f'2026-02-{rng.randrange(9, 13):02}T{rng.randrange(5):02}:00:00', rng.randrange(700))
             for i in range(100, 1800)]
    banco.executemany('INSERT INTO envios VALUES (?, ?, ?, ?, ?)', dados)
    esperado = [(id_, h, p) for id_, c, s, h, p in dados
                if c.lower() == 'sul' and s == 'devolvido' and p >= 300 and '10' <= h[8:10] <= '11']
    esperado.sort(key=lambda l: (l[1], l[0]), reverse=True)
    recebidos = []
    hora, id_ = None, None
    for _ in range(len(esperado) // 11 + 2):
        pagina = consultar(banco, situacao='devolvido', peso_minimo=300, limite=11, cursor_hora=hora, cursor_id=id_)
        assert len(pagina) <= 11
        if not pagina:
            break
        recebidos.extend(pagina)
        id_, hora, _ = pagina[-1]
    assert recebidos == esperado


PRONTOS = dict(centro='sul', situacao='entregue', hora_inicio='2026-02-10T00:00:00',
    hora_fim='2026-02-11T23:59:59', peso_minimo=None, limite=20,
    cursor_hora=None, cursor_id=None, peso_maximo=None, cursor_sentido='anteriores', inicio_base='2026-02-10T00:00:00',
    fim_base='2026-02-11T23:59:59', ate_id=None, auditar_excluidos=0)


def sql(nome):
    return (ROOT / nome).read_text(encoding='utf-8')


def preparar(**parametros):
    valores = dict(centro='sul', inicio='2026-02-10', fim='2026-02-11', limite=20,
                   situacao=None, peso_minimo=None, cursor_hora=None, cursor_id=None, peso_maximo=None, cursor_sentido=None, ate_id=None, auditar_excluidos=None)
    valores.update(parametros)
    db = sqlite3.connect(':memory:')
    try:
        cursor = db.execute(sql('janela.sql'), valores)
        return dict(zip((coluna[0] for coluna in cursor.description), cursor.fetchone()))
    finally:
        db.close()


def resumo(banco, parametros):
    cursor = banco.execute(sql('resumo.sql'), parametros)
    return [dict(zip((coluna[0] for coluna in cursor.description), linha)) for linha in cursor]


def banco_isolado():
    db = sqlite3.connect(':memory:')
    db.execute("""CREATE TABLE envios (id INTEGER PRIMARY KEY, centro TEXT,
                  situacao TEXT, ocorrido_em TEXT, peso_g INTEGER)""")
    db.executemany('INSERT INTO envios VALUES (?,?,?,?,?)', [
        (1,'SUL','entregue','2026-02-10T05:59:59',10),
        (2,'sul','entregue','2026-02-10T06:00:00',20),
        (3,'Sul','entregue','2026-02-10T06:00:00',25),
        (4,'Sul','entregue','2026-02-11T12:00:00',15),
        (5,'Sul','entregue','2026-02-13T18:00:00',30),
        (6,'Norte','entregue','2026-02-11T13:00:00',40),
        (7,'Sul','devolvido','2026-02-11T12:00:00',16),
    ])
    return db


def test_integracao_relatorio_ignora_limite_e_respeita_cursor():
    from contextlib import closing
    with closing(banco_isolado()) as db:
        db.executescript(sql('indices.sql'))
        argumentos = preparar(fim='2026-02-13',limite=1,cursor_hora='2026-02-10T06:00:00',cursor_id=3)
        pagina = db.execute(sql('buscar.sql'),argumentos).fetchall()
        linhas = resumo(db,argumentos)
        assert [x[0] for x in pagina] == [2]
        total = linhas[0]
        assert (total['envios'],total['peso_total'],total['primeiro_id'],total['ultimo_id']) == (2,30,1,2)


def test_etapa_janela_preenche_vinculos_de_intervalo():
    assert preparar(fim='9999-12-31') == {**PRONTOS,'hora_fim':'9999-12-31T23:59:59','fim_base':'9999-12-31T23:59:59'}


def test_etapa_janela_preserva_cursor_externo():
    pronto = preparar(situacao='devolvido',peso_minimo=10,cursor_hora='2026-02-12T00:00:00',cursor_id=-1)
    assert pronto == {**PRONTOS,'situacao':'devolvido','peso_minimo':10,
                      'cursor_hora':'2026-02-12T00:00:00','cursor_id':-1}


def test_etapa_janela_descarta_os_dois_campos_do_cursor_parcial():
    assert preparar(cursor_hora='2026-02-01T07:00:00') == PRONTOS
    assert preparar(cursor_id=12) == PRONTOS


def test_etapa_indice_reaplicavel_e_sem_efeito_nas_linhas():
    from contextlib import closing
    with closing(banco_isolado()) as db:
        dados = db.execute('SELECT * FROM envios ORDER BY id').fetchall()
        db.executescript(sql('indices.sql'))
        db.executescript(sql('indices.sql'))
        assert db.execute('SELECT * FROM envios ORDER BY id').fetchall() == dados
        assert db.execute('PRAGMA index_list(envios)').fetchall()


def test_etapa_busca_aplica_cursor_exclusivo_ao_mesmo_horario():
    from contextlib import closing
    with closing(banco_isolado()) as db:
        prontos = {**PRONTOS, 'hora_fim':'2026-02-10T06:00:00',
                   'cursor_hora':'2026-02-10T06:00:00','cursor_id':3, 'peso_minimo':20}
        assert db.execute(sql('buscar.sql'),prontos).fetchall() == [(2,'2026-02-10T06:00:00',20)]


def test_etapa_busca_limite_zero_e_situacao_literal():
    from contextlib import closing
    with closing(banco_isolado()) as db:
        assert db.execute(sql('buscar.sql'),{**PRONTOS,'limite':0}).fetchall() == []
        assert db.execute(sql('buscar.sql'),{**PRONTOS,'situacao':'devolvido'}).fetchall() == [(7,'2026-02-11T12:00:00',16)]


def test_etapa_resumo_limites_turno_e_extremos_com_empate():
    from contextlib import closing
    with closing(banco_isolado()) as db:
        linhas = resumo(db,{**PRONTOS,'hora_fim':'2026-02-13T23:59:59'})
        assert [(x['nivel'],x['turno']) for x in linhas] == [
            ('periodo',None),('dia',None),('turno',0),('turno',1),
            ('dia',None),('turno',2),('dia',None),('turno',3)]
        assert (linhas[3]['primeiro_id'],linhas[3]['ultimo_id'],linhas[3]['peso_minimo'],linhas[3]['peso_maximo']) == (2,3,20,25)


def test_etapa_resumo_deltas_so_com_dia_contiguo():
    from contextlib import closing
    with closing(banco_isolado()) as db:
        linhas = resumo(db,{**PRONTOS,'hora_fim':'2026-02-13T23:59:59'})
        assert linhas[0]['dias_ativos'] == 3
        assert [(x['turnos_ativos'],x['diferenca_envios'],x['diferenca_peso']) for x in linhas if x['nivel']=='dia'] == [
            (2,None,None),(1,-2,-40),(1,None,None)]


def test_etapa_resumo_recorte_vazio():
    from contextlib import closing
    with closing(banco_isolado()) as db:
        assert resumo(db,{**PRONTOS,'peso_minimo':101}) == []


def test_etapa_janela_direcional_nao_amplia_faixa_nem_ativa_cursor_incompleto():
    r = preparar(cursor_sentido='posteriores',cursor_hora='2026-02-10T08:00:00',cursor_id=11,peso_maximo=700)
    assert r == {**PRONTOS,'cursor_sentido':'posteriores','peso_maximo':700,
                 'hora_inicio':'2026-02-10T08:00:00','cursor_hora':'2026-02-10T08:00:00','cursor_id':11}
    assert preparar(cursor_sentido='posteriores',cursor_id=11) == {**PRONTOS,'cursor_sentido':'posteriores'}


def test_etapa_pagina_e_resumo_leem_filtro_de_peso_preparado_antes_do_limite():
    from contextlib import closing
    with closing(banco_isolado()) as db:
        prontos = {**PRONTOS,'peso_minimo':20,'peso_maximo':20,'limite':1}
        assert db.execute(sql('buscar.sql'),prontos).fetchall() == [(2,'2026-02-10T06:00:00',20)]
        assert resumo(db,prontos)[0]['envios'] == 1
        assert resumo(db,{**prontos,'peso_minimo':21}) == []


def test_integracao_direcao_posterior_desempata_id_e_reconcilia_relatorio():
    from contextlib import closing
    with closing(banco_isolado()) as db:
        db.executescript(sql('indices.sql'))
        prontos = preparar(cursor_sentido='posteriores',cursor_hora='2026-02-10T06:00:00',cursor_id=2,
                           peso_minimo=15,peso_maximo=25,limite=1)
        assert db.execute(sql('buscar.sql'),prontos).fetchall() == [(4,'2026-02-11T12:00:00',15)]
        total = resumo(db,prontos)[0]
        assert (total['envios'],total['peso_total'],total['primeiro_id'],total['ultimo_id']) == (2,40,3,4)


def test_integracao_plano_indexado_e_posterior_fora_da_faixa():
    from contextlib import closing
    with closing(banco_isolado()) as db:
        db.executescript(sql('indices.sql'))
        prontos = preparar(cursor_sentido='posteriores',cursor_hora='2026-02-13T18:00:00',
                           cursor_id=4,peso_maximo=30)
        assert db.execute(sql('buscar.sql'),prontos).fetchall() == []
        plano = [linha[-1].lower().replace(' ','') for linha in db.execute(
            'EXPLAIN QUERY PLAN ' + sql('buscar.sql'),prontos)]
        assert any('search' in d and 'index' in d and ('centro=?' in d or '<expr>=?' in d)
                   and 'ocorrido_em>?' in d and 'ocorrido_em<?' in d for d in plano)
        assert all('tempb-tree' not in d for d in plano)


def test_etapa_janela_preserva_limites_base_e_teto_negativo():
    r = preparar(cursor_sentido='posteriores',cursor_hora='2026-02-11T00:00:00',
                 cursor_id=2,ate_id=-3,auditar_excluidos=1)
    assert r['inicio_base'] == PRONTOS['inicio_base'] and r['fim_base'] == PRONTOS['fim_base']
    assert (r['hora_inicio'],r['hora_fim'],r['ate_id'],r['auditar_excluidos']) == (
        '2026-02-11T00:00:00',PRONTOS['fim_base'],-3,1)


def test_etapa_busca_restringe_id_antes_de_paginar_com_parametros_prontos():
    from contextlib import closing
    with closing(banco_isolado()) as db:
        p = {**PRONTOS, 'ate_id':2, 'limite':1}
        assert db.execute(sql('buscar.sql'),p).fetchall() == [(2,'2026-02-10T06:00:00',20)]


def test_etapa_resumo_exclui_apenas_cursor_e_pode_emitir_so_a_linha_extra():
    from contextlib import closing
    with closing(banco_isolado()) as db:
        p = {**PRONTOS,'hora_fim':'2026-02-10T05:59:59','ate_id':3,
             'cursor_hora':'2026-02-10T05:59:59','cursor_id':1,'auditar_excluidos':1,'peso_minimo':20}
        linhas = resumo(db,p)
        assert len(linhas) == 1
        x = linhas[0]
        assert (x['nivel'],x['envios'],x['peso_total'],x['dias_ativos']) == ('excluidos_cursor',2,45,1)
        assert (x['primeiro_id'],x['ultimo_id'],x['turnos_ativos']) == (2,3,None)


def test_integracao_posteriores_auditados_conciliam_faixa_id_peso_e_tempo():
    from contextlib import closing
    with closing(banco_isolado()) as db:
        db.executescript(sql('indices.sql'))
        p = preparar(cursor_sentido='posteriores',cursor_hora='2026-02-10T06:00:00',cursor_id=2,
                     ate_id=3,auditar_excluidos=1,peso_minimo=15,peso_maximo=30)
        assert [x[0] for x in db.execute(sql('buscar.sql'),p)] == [3]
        total, excluidos, *_ = resumo(db,p)
        assert (total['nivel'],total['envios'],total['peso_total']) == ('periodo',1,25)
        assert (excluidos['nivel'],excluidos['envios'],excluidos['peso_total']) == ('excluidos_cursor',1,20)


def test_integracao_cursor_incompleto_auditoria_nao_inventa_excluidos():
    from contextlib import closing
    with closing(banco_isolado()) as db:
        db.executescript(sql('indices.sql'))
        p = preparar(cursor_id=2,ate_id=2,auditar_excluidos=1)
        linhas = resumo(db,p)
        assert linhas[0]['envios'] == 2
        assert all(x['nivel'] != 'excluidos_cursor' for x in linhas)


def test_integracao_ancora_anterior_a_faixa_e_limite_zero_auditam_tudo_e_indexam():
    from contextlib import closing
    with closing(banco_isolado()) as db:
        db.executescript(sql('indices.sql'))
        p = preparar(cursor_hora='2026-02-09T00:00:00',cursor_id=9,
                     ate_id=4,peso_maximo=25,limite=0,auditar_excluidos=1)
        assert db.execute(sql('buscar.sql'),p).fetchall() == []
        plano = [linha[-1].lower().replace(' ','') for linha in db.execute(
            'EXPLAIN QUERY PLAN ' + sql('buscar.sql'),p)]
        assert any('search' in d and 'index' in d and 'ocorrido_em>?' in d and 'ocorrido_em<?' in d for d in plano)
        assert all('tempb-tree' not in d for d in plano)
        assert [(x['nivel'],x['envios'],x['peso_total']) for x in resumo(db,p)] == [('excluidos_cursor',4,70)]
