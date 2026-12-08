import subprocess
import sys
from pathlib import Path

import pytest

from movimentos import contar_janelas, contar_por_canal
from entradas import ler_eventos
from indice import IndiceInstantes
from relatorio import consolidar, consolidar_variacoes, relatar, relatar_variacao


def test_ambos_os_limites_inclusivos():
    assert IndiceInstantes([0, 2, 3, 7, 8]).contar((2, 7)) == 3



def test_integracao_janelas_invertidas():
    r = relatar('canal,instante\nA,1\nA,2', [q('a', 'A', (2, 1)), q('b', 'A', (3, -3))])
    assert [c['contagem'] for c in r['consultas']] == [0, 0]
    assert r['totais'] == {'A': 0} and r['total'] == 0


def test_instantes_negativos():
    assert contar_janelas([-2, -3, -1, 0], [(-99, -1), (-3, -2)]) == [3, 2]



def test_contrato_anterior_instantes_vazios():
    assert contar_janelas([], [(1, 2), (3, 2)]) == [0, 0]



def test_integracao_preserva_ordem_e_repeticao_das_consultas():
    r = relatar('canal,instante\nA,3\nB,3\nA,2\nA,5\nA,1',
                [q('4', 'A', (1, 5)), q('3', 'B', (3, 3)), q('2', 'A', (1, 5)), q('1', 'A', (4, 5))])
    assert [(c['id'], c['canal'], c['contagem']) for c in r['consultas']] == [
        ('4', 'A', 4), ('3', 'B', 1), ('2', 'A', 4), ('1', 'A', 1)]
    assert r['totais'] == {'A': 9, 'B': 1} and r['total'] == 10


def test_integracao_modos_mistos_limites_enormes_e_intervalo_invertido():
    x = 10**80
    texto = f'canal,instante\nA,{x + 1}\nA, {x} \nA,{x}\nA,-{x}'
    r = relatar(texto, [q('a', 'A', (x, x)), q('b', 'A', (x, x + 1, 1, True)),
                        q('c', 'A', (x, -x, None, True)), q('d', 'A', (-x, x, 0, True))])
    assert [c['contagem'] for c in r['consultas']] == [2, 1, 0, 2]
    assert r['total'] == 5


def test_integracao_oraculo_direto_modos_mistos_com_seed():
    from random import Random
    rng = Random(707)
    dados = [(rng.choice('AB'), rng.randrange(-500, 501)) for _ in range(1200)]
    consultas, esperado, totais = [], [], {}
    for i in range(420):
        canal = rng.choice('ABC')
        inicio, fim = rng.randrange(-550, 550), rng.randrange(-550, 550)
        resto, distintos, excluir = rng.choice([None, 0, 1, 2, 3]), rng.choice([True, False]), rng.choice([True, False])
        consultas.append(q(f'q{i}', canal, (inicio, fim, resto, distintos, excluir)))
        dentro = [t for c, t in dados if c == canal and inicio <= t and (t < fim if excluir else t <= fim)
                  and (resto is None or t % 4 == resto)]
        esperado.append(len(set(dentro) if distintos else dentro))
        totais[canal] = totais.get(canal, 0) + esperado[-1]
    r = relatar('canal,instante\n' + '\n'.join(f'{c},{t}' for c, t in dados), consultas)
    assert [c['contagem'] for c in r['consultas']] == esperado
    assert r['totais'] == totais and r['total'] == sum(esperado)


def test_intervalo_semiaberto_com_filtragem_e_ponto():
    dados = [3, 3, -1, -1, -5, 0, 4]
    assert contar_janelas(dados, [(-5, 3, 3, True, True), (-1, 3, 3, False, True),
                                  (-1, -1, 3, False, True), (3, 3, 3, False, False)]) == [2, 2, 0, 2]


def test_valida_comprimento_e_resto_mesmo_em_janela_vazia():
    import pytest
    for invalida in ((1,), (0, 0, 1), (2, 1, 4, False), (1, 1, -1, True, True)):
        with pytest.raises(ValueError):
            contar_janelas([], [invalida])


def q(id_, canal, janela):
    return dict(id=id_, canal=canal, janela=janela)


def test_leitura_trim_duplicatas_e_aspas():
    assert ler_eventos('canal,instante\n" a,b ",-2\n" a,b ",-2') == {'a,b': [-2, -2]}


def test_leitura_linha_e_sinal_invalido():
    import pytest
    for linha in ('B,+1', 'Z,１２', '"Z,0', 'Z,1,2'):
        with pytest.raises(ValueError):
            ler_eventos('canal,instante\n' + linha)


def test_consolidacao_soma_canais_sem_omitir_zeros():
    linhas = [dict(id='z', canal='X', contagem=2), dict(id='a', canal='Y', contagem=0),
              dict(id='b', canal='X', contagem=9)]
    r = consolidar(iter(linhas))
    assert r == dict(consultas=linhas, totais={'X': 11, 'Y': 0}, total=11)
    r['consultas'][0]['contagem'] = -1
    assert linhas[0]['contagem'] == 2


def test_consolidacao_sem_linhas():
    assert consolidar([]) == dict(consultas=[], totais={}, total=0)


def test_executor_rejeita_id_repetido_mesmo_em_canais_diferentes():
    import pytest
    with pytest.raises(ValueError):
        contar_por_canal({'A': [1]}, [q('x','A',(1,1)), q('x','B',(1,1))])


def test_consulta_usa_indice_independente_da_lista():
    dados = [-1, 3, 3]
    indice = IndiceInstantes(dados)
    dados.clear()
    assert indice.contar((-1,3,3,True)) == 2
    assert indice.contar((-1,3,3,False,True)) == 1


def test_integracao_relatorio_csv_multi_canal():
    r = relatar('canal,instante\nA,-1\nA,3\nA,3\nB,3\nB,8',
        [q('Z','B',(0,8)),q('Y','A',(-1,3,3,True)),q('X','A',(-1,3,None,False,True))])
    assert [c['contagem'] for c in r['consultas']] == [2,2,1]
    assert r['totais'] == {'A':3,'B':2} and r['total'] == 5


def test_integracao_canal_ausente_retorna_zero_mas_valida():
    import pytest
    r = relatar('canal,instante\nA,-4', [q('a','x',(-9,0))])
    assert r['totais'] == {'x':0}
    with pytest.raises(ValueError):
        relatar('canal,instante\n', [q('x','x',(12,0,8,True))])


def test_integracao_canais_literais_na_saida():
    r = relatar('canal,instante\nÉ,1\né,1\nÉ,1', [q('a','é',(1,1)),q('A','É',(1,1))])
    assert [c['id'] for c in r['consultas']] == ['a','A']
    assert r['totais'] == {'é':1,'É':2}


def test_integracao_dados_grandes_em_subprocesso():
    from textwrap import dedent
    script = dedent("""
    from relatorio import relatar
    n = 100_000
    dados = 'canal,instante\\n' + '\\n'.join(f'A,{i//2}' for i in range(n-1,-1,-1))
    consultas = [dict(id=str(i),canal='A',janela=(i//2,i//2,None,i%2==0)) for i in range(n)]
    r = relatar(dados, consultas)
    assert r['total'] == 150_000 and len(r['consultas']) == n
    assert [l['contagem'] for l in r['consultas'][:10]] == [1,2]*5
    """)
    subprocess.run([sys.executable,'-c',script], check=True, timeout=15,
        cwd=Path(__file__).resolve().parents[1])


def test_exporta_contagens_prontas_sem_depender_de_indice():
    from csv import reader
    from io import StringIO
    from relatorio import exportar_csv

    linhas = [dict(id='x,"é"', canal='A', contagem=0), dict(id='2', canal='C,1', contagem=40)]
    texto = exportar_csv(linhas)
    assert texto.endswith('\r\n')
    assert list(reader(StringIO(texto, newline=''))) == [
        ['id','canal','contagem'], ['x,"é"','A','0'], ['2','C,1','40']]

def test_etapa_intersecao_com_empate_de_fim_exclusivo_e_duplicatas():
    i = IndiceInstantes([-5,-1,-1,3,3,7,8])
    assert i.comparar((-5,3,3,False),(-1,3,3,False,True)) == {
        'antes':5,'depois':2,'comuns':2,'entraram':0,'sairam':3}
    assert i.comparar((-5,-1,3,True),(-1,7,3,True)) == {
        'antes':2,'depois':3,'comuns':1,'entraram':2,'sairam':1}


def test_etapa_consolida_medidas_prontas_sem_recalcular_contagens():
    linhas = [dict(id='a',canal='x',antes=2,depois=4,comuns=1,entraram=3,sairam=1),
              dict(id='b',canal='x',antes=1,depois=0,comuns=0,entraram=0,sairam=1),
              dict(id='c',canal='Z',antes=0,depois=0,comuns=0,entraram=0,sairam=0)]
    r = consolidar_variacoes(linhas)
    assert r['totais']['x'] == {'antes':3,'depois':4,'comuns':1,'entraram':3,'sairam':2}
    assert r['total'] == r['totais']['x']
    assert r['totais']['Z']['comuns'] == 0
    linhas[0]['comuns'] = 0
    assert r['consultas'][0]['comuns'] == 1


def test_integracao_janelas_com_limite_enorme_canal_literal_e_repeticoes():
    grande = 2**53+1
    texto = f'canal,instante\nA,{grande}\nA,{grande}\nA,{grande+1}\na,{grande}'
    r = relatar_variacao(texto,[
        dict(id='a',canal='A',antes=(grande,grande),depois=(grande,grande+1)),
        dict(id='b',canal='a',antes=(grande,grande+1,None,False,True),depois=(grande,grande,None,False,True)),
    ])
    assert r['total'] == {'antes':3,'depois':3,'comuns':2,'entraram':1,'sairam':1}
    assert r['totais']['a']['sairam'] == 1


def test_integracao_comparacao_rejeita_filtros_distintos_mesmo_em_canal_ausente():
    with pytest.raises(ValueError):
        relatar_variacao('canal,instante', [dict(id='a',canal='ausente',antes=(2,0,1,False),depois=(0,3,2,False))])
