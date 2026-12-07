import sqlite3
from contextlib import contextmanager
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
AMOSTRA = [(1, ' ANA@Exemplo.COM ', 555), (12, 'ana@exemplo.com', 0), (90, 'bia+x@exemplo.com  ', 1200)]


@contextmanager
def abrir(pedidos):
    db = sqlite3.connect(':memory:')
    try:
        db.executescript("""
            PRAGMA foreign_keys=ON;
            CREATE TABLE pedidos (id INTEGER PRIMARY KEY, email TEXT NOT NULL, total_centavos INTEGER NOT NULL);
            CREATE TABLE alheia (marca TEXT);
            INSERT INTO alheia VALUES ('preservar');
        """)
        db.executemany('INSERT INTO pedidos VALUES (?, ?, ?)', pedidos)
        db.commit()
        yield db
    finally:
        db.close()


def migrar(db):
    etapas = ('normalizar.sql', 'migracao.sql', 'conferir.sql')
    db.executescript('BEGIN;\n' + '\n'.join(sql(nome) for nome in etapas) + '\nCOMMIT;')


def test_integracao_colunas_do_esquema_final():
    with abrir(AMOSTRA) as db:
        migrar(db)
        info = db.execute('PRAGMA table_info(pedidos)').fetchall()
        assert {c[1]: c[2].upper() for c in info} == {
            'id': 'INTEGER', 'cliente_id': 'INTEGER', 'total_centavos': 'INTEGER'
        }
        assert next(c for c in info if c[1] == 'id')[5] == 1
        clientes = db.execute('PRAGMA table_info(clientes)').fetchall()
        assert {c[1]: c[2].upper() for c in clientes} == {'id': 'INTEGER', 'email': 'TEXT'}
        assert next(c for c in clientes if c[1] == 'id')[5] == 1



def test_integracao_preserva_ids_totais_e_relacoes():
    linhas = AMOSTRA + [(-4, 'BIA+X@EXEMPLO.COM', -22), (400, 'ana+loja@exemplo.com', 2)]
    with abrir(linhas) as db:
        migrar(db)
        assert db.execute("""SELECT p.id, c.email, p.total_centavos
                             FROM pedidos p JOIN clientes c ON c.id = p.cliente_id
                             ORDER BY p.id""").fetchall() == [
            (id_, email.split('@')[0].strip().lower().split('+')[0] + '@exemplo.com', valor)
            for id_, email, valor in sorted(linhas)
        ]


def test_integracao_fk_impede_pedido_orfao_e_permanece_ativa():
    with abrir(AMOSTRA) as db:
        migrar(db)
        assert db.execute('PRAGMA foreign_keys').fetchone() == (1,)
        assert db.execute('PRAGMA foreign_key_check').fetchall() == []
        orfao = db.execute('SELECT MAX(id) + 1 FROM clientes').fetchone()[0]
        with pytest.raises(sqlite3.IntegrityError):
            db.execute('INSERT INTO pedidos VALUES (1000, ?, 1)', (orfao,))
            db.commit()


def test_integracao_fk_impede_remocao_de_cliente_vinculado():
    with abrir(AMOSTRA) as db:
        migrar(db)
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("DELETE FROM clientes WHERE email = 'ana@exemplo.com'")
            db.commit()


def test_integracao_esquema_vazio_migra_e_confirma():
    with abrir([]) as db:
        migrar(db)
        assert not db.in_transaction
        assert db.execute('SELECT id, cliente_id, total_centavos FROM pedidos').fetchall() == []
        assert db.execute('SELECT * FROM clientes').fetchall() == []



def test_integracao_rollback_preserva_esquema_quando_commit_falha():
    with abrir(AMOSTRA) as db:
        anterior = db.execute('SELECT type, name, sql FROM sqlite_master ORDER BY name').fetchall()

        def negar_commit(acao, argumento, *_):
            return sqlite3.SQLITE_DENY if acao == sqlite3.SQLITE_TRANSACTION and argumento == 'COMMIT' else sqlite3.SQLITE_OK

        db.set_authorizer(negar_commit)
        with pytest.raises(sqlite3.DatabaseError):
            migrar(db)
        db.set_authorizer(None)
        db.rollback()
        assert db.execute('SELECT type, name, sql FROM sqlite_master ORDER BY name').fetchall() == anterior
        assert db.execute('SELECT * FROM pedidos ORDER BY id').fetchall() == AMOSTRA

def clientes(db):
    return dict(db.execute('SELECT email, id FROM clientes'))



def test_integracao_alias_restrito_ao_dominio_exato_e_primeiro_sinal():
    with abrir([(5, 'B+X+Y@EXEMPLO.COM', 12), (8, 'b@exemplo.com', 0),
                (12, 'b+x@sub.exemplo.com', 3), (13, 'b@sub.exemplo.com', 3),
                (20, '+x@exemplo.com', 3)]) as db:
        migrar(db)
        assert clientes(db) == {'b@exemplo.com': 5, 'b+x@sub.exemplo.com': 12,
                                'b@sub.exemplo.com': 13, '+x@exemplo.com': 20}



def test_integracao_consulta_do_cliente_usa_indice_apos_confirmar():
    with abrir(AMOSTRA) as db:
        migrar(db)
        detalhes = db.execute('EXPLAIN QUERY PLAN SELECT id FROM pedidos WHERE cliente_id = ?', (1,)).fetchall()
        assert any('search' in d.lower() and 'index' in d.lower()
                   and 'cliente_id=?' in d.replace(' ', '').lower() for *_, d in detalhes)



def test_integracao_migracao_com_seed_conserva_totais_e_ids():
    from random import Random
    rng = Random(403)
    registros, canonicos = [], {}
    for id_ in rng.sample(range(-700, 700), 900):
        local = f'cliente{rng.randrange(67)}'
        sufixo = rng.choice(('', '+compras', '+loja+2'))
        dominio = rng.choice(('exemplo.com', 'externo.com'))
        canonico = local + (sufixo if dominio == 'externo.com' else '') + '@' + dominio
        email = f'\t{(local + sufixo).upper()}@{dominio.upper()}\r '
        registros.append((id_, email, rng.randrange(-2**60, 2**60)))
        canonicos[id_] = canonico
    ids = {e: min(i for i, s in canonicos.items() if s == e) for e in set(canonicos.values())}
    with abrir(registros) as db:
        migrar(db)
        assert clientes(db) == ids
        assert db.execute('SELECT * FROM pedidos ORDER BY id').fetchall() == [
            (id_, ids[canonicos[id_]], total) for id_, _, total in sorted(registros)]


def sql(nome):
    return (ROOT / nome).read_text(encoding='utf-8')


def criar_temporaria(db, linhas, *, originais=None):
    db.execute("""CREATE TEMP TABLE entrada_migracao(
        id INTEGER PRIMARY KEY, email TEXT NOT NULL, total_centavos INTEGER NOT NULL)""")
    if originais is None:
        originais = [(id_, normalizado, total) for id_, normalizado, _, _, total in linhas]
    db.executemany('INSERT INTO entrada_migracao VALUES (?,?,?)', originais)
    db.execute("""CREATE TEMP TABLE emails_migracao(
        id INTEGER PRIMARY KEY, normalizado TEXT, canonico TEXT, dominio TEXT, total_centavos INTEGER)""")
    db.executemany('INSERT INTO emails_migracao VALUES (?,?,?,?,?)', linhas)


def novo_esquema(db, clientes, pedidos):
    db.executescript("""
        DROP TABLE pedidos;
        CREATE TABLE clientes(id INTEGER PRIMARY KEY, email TEXT NOT NULL UNIQUE);
        CREATE TABLE pedidos(id INTEGER PRIMARY KEY, cliente_id INTEGER NOT NULL REFERENCES clientes(id), total_centavos INTEGER NOT NULL);
    """)
    db.executemany('INSERT INTO clientes VALUES (?,?)',clientes)
    db.executemany('INSERT INTO pedidos VALUES (?,?,?)',pedidos)


def auditoria_fixa(db, linhas):
    db.execute("""CREATE TABLE auditoria_migracao(cliente_id INTEGER, dominio TEXT, pedidos INTEGER,
        variantes INTEGER, aliases_removidos INTEGER, pedidos_negativos INTEGER, menor_total INTEGER, maior_total INTEGER)""")
    db.executemany('INSERT INTO auditoria_migracao VALUES (?,?,?,?,?,?,?,?)',linhas)


def test_integracao_fotografia_congelada_da_migracao():
    with abrir([(1,'A+x@exemplo.com',-3),(2,'a+X@EXEMPLO.COM',7),(3,'a@exemplo.com',100),
               (4,'x@outro.com',101)]) as db:
        migrar(db)
        assert db.execute('SELECT name FROM sqlite_temp_master WHERE name=?',('emails_migracao',)).fetchall() == []
        db.execute('UPDATE pedidos SET total_centavos=1000 WHERE id=3')
        parcial = db.execute(sql('resumo.sql')).fetchall()
        assert parcial == [(None,2,4,3,2,1,-3,101,1,3,1),
                           ('exemplo.com',1,3,2,2,1,-3,100,1,3,1),
                           ('outro.com',1,1,1,0,0,101,101,0,1,4)]


def test_etapa_normalizacao_somente_trim_ascii_indicado():
    with abrir([(1,' \t A+L@EXEMPLO.COM \r\n',11),(2,'\vA@EXEMPLO.COM ',9)]) as db:
        db.executescript(sql('normalizar.sql'))
        assert db.execute('SELECT * FROM emails_migracao ORDER BY id').fetchall() == [
            (1,'a+l@exemplo.com','a@exemplo.com','exemplo.com',11),
            (2,'\va@exemplo.com','\va@exemplo.com','exemplo.com',9)]


def test_etapa_normalizacao_restringe_dominio_e_inicio_do_local():
    with abrir([(1,'+A+B@EXEMPLO.COM',0),(2,'A+B+C@EXEMPLO.COM',1),(3,'A+B@SUB.EXEMPLO.COM',-2)]) as db:
        db.executescript(sql('normalizar.sql'))
        assert db.execute('SELECT id, canonico FROM emails_migracao ORDER BY id').fetchall() == [
            (1,'+a+b@exemplo.com'),(2,'a@exemplo.com'),(3,'a+b@sub.exemplo.com')]


def test_etapa_migracao_usa_dados_preparados_e_id_minimo():
    with abrir([(2,'antigo@ignorar.com',0)]) as db:
        criar_temporaria(db,[(2,'b+x@exemplo.com','b@exemplo.com','exemplo.com',7),
                             (-8,'b@exemplo.com','b@exemplo.com','exemplo.com',-1)])
        db.executescript(sql('migracao.sql'))
        assert db.execute('SELECT * FROM clientes').fetchall() == [(-8,'b@exemplo.com')]
        assert db.execute('SELECT * FROM pedidos ORDER BY id').fetchall() == [(-8,-8,-1),(2,-8,7)]


def test_etapa_migracao_forma_fk_e_indice_sem_conferencia():
    with abrir([]) as db:
        criar_temporaria(db,[(0,'a@a.com','a@a.com','a.com',1)])
        db.executescript(sql('migracao.sql'))
        with pytest.raises(sqlite3.IntegrityError):
            db.execute('INSERT INTO pedidos VALUES (1,9,8)')
        assert db.execute('PRAGMA index_list(pedidos)').fetchall()


def test_etapa_conferencia_detecta_total_divergente():
    with abrir([]) as db:
        novo_esquema(db,[(1,'a@a.com')],[(1,1,8)])
        criar_temporaria(db,[(1,'a@a.com','a@a.com','a.com',7)])
        with pytest.raises(sqlite3.DatabaseError):
            db.executescript(sql('conferir.sql'))


def test_etapa_conferencia_detecta_cliente_com_id_nao_minimo():
    with abrir([]) as db:
        novo_esquema(db,[(2,'a@a.com')],[(1,2,8),(2,2,4)])
        criar_temporaria(db,[(1,'a@a.com','a@a.com','a.com',8),(2,'a@a.com','a@a.com','a.com',4)])
        with pytest.raises(sqlite3.DatabaseError):
            db.executescript(sql('conferir.sql'))


def test_etapa_conferencia_distintas_e_negativos_sem_somar_totais():
    with abrir([]) as db:
        novo_esquema(db,[(1,'a@a.com')],[(1,1,-2**63),(2,1,-2**63),(3,1,2**63-1)])
        criar_temporaria(db,[(1,'a@a.com','a@a.com','a.com',-2**63),(2,'a@a.com','a@a.com','a.com',-2**63),
                             (3,'a@a.com','a@a.com','a.com',2**63-1)])
        db.executescript(sql('conferir.sql'))
        assert db.execute('SELECT * FROM auditoria_migracao').fetchall() == [(1,'a.com',3,1,0,2,-2**63,2**63-1)]


def test_etapa_resumo_desempata_por_id_independente_do_dominio():
    with abrir([]) as db:
        auditoria_fixa(db,[(1,'a.com',3,2,2,1,-19,4),(-1,'a.com',3,1,0,0,0,51),
                           (-9,'z.com',3,1,0,1,-44,70)])
        linhas = db.execute(sql('resumo.sql')).fetchall()
        assert linhas == [(None,3,9,4,2,2,-44,70,1,3,-9),
                          ('a.com',2,6,3,2,1,-19,51,1,3,-1),
                          ('z.com',1,3,1,0,1,-44,70,0,3,-9)]


def test_etapa_resumo_vazio_tem_total_unico():
    with abrir([]) as db:
        auditoria_fixa(db,[])
        assert db.execute(sql('resumo.sql')).fetchall() == [(None,0,0,0,0,0,None,None,0,None,None)]


def test_etapa_variantes_agregam_dados_preparados_sem_expor_normais():
    with abrir([]) as db:
        novo_esquema(db,[(-3,'a@exemplo.com')],[(-3,-3,2),(1,-3,-8),(2,-3,10)])
        criar_temporaria(db,[(-3,'a@exemplo.com','a@exemplo.com','exemplo.com',2),
            (1,'a+x@exemplo.com','a@exemplo.com','exemplo.com',-8),(2,'a+x@exemplo.com','a@exemplo.com','exemplo.com',10)])
        db.executescript(sql('conferir.sql'))
        assert db.execute('SELECT * FROM auditoria_variantes ORDER BY primeiro_pedido').fetchall() == [
            (-3,-3,0,1,0,2,2),(-3,1,1,2,1,-8,10)]
        assert db.execute('SELECT * FROM auditoria_repeticoes').fetchall() == [(-3,'exemplo.com',1,2,2)]


def test_etapa_conferencia_rejeita_dominio_inconsistente_mesmo_com_pedido_igual():
    with abrir([]) as db:
        novo_esquema(db,[(1,'a@a.com')],[(1,1,5)])
        criar_temporaria(db,[(1,'a@b.com','a@a.com','a.com',5)])
        with pytest.raises(sqlite3.DatabaseError):
            db.executescript(sql('conferir.sql'))


def test_integracao_variantes_reconciliam_aliases_e_sobrevivem_a_alteracao_dos_pedidos():
    with abrir([(-8,' A+x@EXEMPLO.COM ',4),(2,'a+X@exemplo.com',-1),
               (3,'a+y@exemplo.com',0),(5,'a@exemplo.com',11),(7,'X+z@outro.com',30)]) as db:
        migrar(db)
        db.execute('DELETE FROM pedidos WHERE id < 5')
        assert db.execute('SELECT * FROM auditoria_repeticoes ORDER BY cliente_id').fetchall() == [
            (-8,'exemplo.com',1,2,3),(7,'outro.com',0,0,0)]
        assert db.execute('SELECT COUNT(*) FROM auditoria_variantes').fetchone() == (4,)
        assert db.execute('SELECT SUM(pedidos_com_alias) FROM auditoria_repeticoes').fetchone() == (3,)


def test_integracao_erro_no_commit_reverte_tambem_detalhes_das_variantes():
    with abrir(AMOSTRA) as db:
        db.set_authorizer(lambda acao, arg, *_: sqlite3.SQLITE_DENY
                          if acao == sqlite3.SQLITE_TRANSACTION and arg == 'COMMIT' else sqlite3.SQLITE_OK)
        with pytest.raises(sqlite3.DatabaseError):
            migrar(db)
        db.set_authorizer(None)
        db.rollback()
        assert db.execute("SELECT name FROM sqlite_master WHERE name GLOB 'auditoria_*'").fetchall() == []
        assert db.execute('SELECT * FROM pedidos ORDER BY id').fetchall() == AMOSTRA


def test_etapa_conferir_rejeita_total_autoconsistente_que_foge_da_prova():
    with abrir([]) as db:
        novo_esquema(db,[(1,'a@a.com')],[(1,1,15)])
        criar_temporaria(db,[(1,'a@a.com','a@a.com','a.com',15)],originais=[(1,' A@A.COM ',14)])
        with pytest.raises(sqlite3.DatabaseError):
            db.executescript(sql('conferir.sql'))


def test_etapa_conferir_rejeita_falta_ou_troca_de_id_na_origem():
    for prova in ([],[(1,'a@a.com',15),(2,'b@b.com',9)],[(1,'b@a.com',15)]):
        with abrir([]) as db:
            novo_esquema(db,[(1,'a@a.com')],[(1,1,15)])
            criar_temporaria(db,[(1,'a@a.com','a@a.com','a.com',15)],originais=prova)
            with pytest.raises(sqlite3.DatabaseError):
                db.executescript(sql('conferir.sql'))


def test_etapa_conferencia_associa_variante_com_prova_pronta_sem_converter_total():
    with abrir([]) as db:
        numero = 2**63-1
        novo_esquema(db,[(-5,'a@exemplo.com')],[(-5,-5,numero),(0,-5,-numero),(3,-5,numero)])
        criar_temporaria(db,[(-5,'a@exemplo.com','a@exemplo.com','exemplo.com',numero),
            (0,'a+loja@exemplo.com','a@exemplo.com','exemplo.com',-numero),
            (3,'a+loja@exemplo.com','a@exemplo.com','exemplo.com',numero)],
            originais=[(-5,' A@EXEMPLO.COM ',numero),(0,'\tA+Loja@EXEMPLO.COM',-numero),(3,'a+loja@exemplo.com',numero)])
        db.executescript(sql('conferir.sql'))
        assert db.execute('SELECT * FROM auditoria_pedidos ORDER BY pedido_id').fetchall() == [
            (-5,-5,-5,numero),(0,-5,0,-numero),(3,-5,0,numero)]


def test_integracao_rastreia_variantes_de_uma_mesma_canonizacao_apos_apagar_pedidos():
    with abrir([(-5,' A@EXEMPLO.COM ',2),(-2,'A+R@EXEMPLO.COM',-5),(4,'a+r@exemplo.com',8),
               (7,'a+z@exemplo.com',9),(9,'x@externo.com',10)]) as db:
        migrar(db)
        db.execute('DELETE FROM pedidos WHERE id < 9')
        assert db.execute('SELECT * FROM auditoria_pedidos ORDER BY pedido_id').fetchall() == [
            (-5,-5,-5,2),(-2,-5,-2,-5),(4,-5,-2,8),(7,-5,7,9),(9,9,9,10)]
        assert db.execute("SELECT name FROM sqlite_temp_master WHERE name IN ('entrada_migracao','emails_migracao')").fetchall() == []


def test_integracao_alteracao_autoconsistente_entre_etapas_reverte_esquema():
    with abrir(AMOSTRA) as db:
        lote = ('BEGIN;\n'+sql('normalizar.sql')
             + "UPDATE emails_migracao SET total_centavos=99 WHERE id=1;\n"
               +sql('migracao.sql')+sql('conferir.sql')+'\nCOMMIT;')
        with pytest.raises(sqlite3.DatabaseError):
            db.executescript(lote)
        db.rollback()
        assert db.execute('SELECT * FROM pedidos ORDER BY id').fetchall() == AMOSTRA
        assert db.execute("SELECT name FROM sqlite_master WHERE name='auditoria_pedidos'").fetchall() == []


def test_integracao_migracao_vazia_limpa_prova_e_cria_auditoria_vazia():
    with abrir([]) as db:
        migrar(db)
        assert db.execute('SELECT * FROM auditoria_pedidos').fetchall() == []
        assert db.execute("SELECT name FROM sqlite_temp_master WHERE name='entrada_migracao'").fetchall() == []
