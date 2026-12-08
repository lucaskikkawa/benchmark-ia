from copy import deepcopy
import csv
from fractions import Fraction
from io import StringIO
from math import ceil
from random import Random

import pytest

import frete


def remessa(id_, peso=1000, **opcoes):
    return {'id': id_, 'peso_g': peso, **opcoes}


def linha(id_, subtotal, cupom, total):
    return dict(id=id_, subtotal_centavos=subtotal, cupom_usado_centavos=cupom, total_centavos=total)


def ler_csv(texto):
    return list(csv.reader(StringIO(texto, newline='')))


def test_integracao_lote_fluxo_basico_com_csv_e_totais():
    r = frete.emitir_lote([remessa('B', 1001, cupom_centavos=30), remessa('A', 1501, expresso=True)])
    texto = r.pop('csv')
    assert r == {
        'remessas': [linha('B', 975, 30, 945), linha('A', 1680, 0, 1680)],
        'total_centavos': 2625, 'cupom_usado_centavos': 30, 'saldo_cupons_centavos': None,
    }
    assert texto.count('\r\n') == texto.count('\n') == 3 and texto.endswith('\r\n')
    assert ler_csv(texto) == [
        ['id', 'subtotal_centavos', 'cupom_usado_centavos', 'total_centavos'],
        ['B', '975', '30', '945'],
        ['A', '1680', '0', '1680'],
    ]


def test_integracao_lote_teto_remoto_deixa_diferenca_para_proximo():
    r = frete.emitir_lote([remessa('r', 1001, remoto=True, expresso=True, cupom_centavos=4000),
                          remessa('p', cupom_centavos=900)], 1000)
    assert r['remessas'] == [linha('r', 1553, 776, 777), linha('p', 750, 224, 526)]
    assert r['saldo_cupons_centavos'] == 0


def test_integracao_lote_piso_fragil_e_envio_na_ordem_recebida():
    dados = [remessa('z', fragil=True, cupom_centavos=5000), remessa('a', cupom_centavos=5000)]
    r = frete.emitir_lote(dados, 860)
    assert r['remessas'] == [linha('z', 1025, 750, 275), linha('a', 750, 110, 640)]
    assert [l['cupom_usado_centavos'] for l in frete.emitir_lote(dados[::-1], 860)['remessas']] == [750, 110]


def test_integracao_lote_csv_preserva_id_unicode_aspas_e_quebras():
    id_ = 'Café, "balcão"\r\n2'
    r = frete.emitir_lote([remessa(id_)], 0)
    assert ler_csv(r['csv']) == [
        ['id', 'subtotal_centavos', 'cupom_usado_centavos', 'total_centavos'],
        [id_, '750', '0', '750'],
    ]


def test_integracao_lote_vazio_emite_cabecalho_e_preserva_verba():
    r = frete.emitir_lote([], 42)
    assert r['remessas'] == [] and r['saldo_cupons_centavos'] == 42
    assert r['total_centavos'] == r['cupom_usado_centavos'] == 0
    assert r['csv'].endswith('\r\n')
    assert ler_csv(r['csv']) == [['id', 'subtotal_centavos', 'cupom_usado_centavos', 'total_centavos']]


def test_integracao_lote_valida_cupom_original_mesmo_com_teto_zero():
    for invalido in (-1, True, 0.5):
        with pytest.raises(ValueError):
            frete.emitir_lote([remessa('a', cupom_centavos=20), remessa('b', cupom_centavos=invalido)], 0)


def test_integracao_lote_rejeita_teto_invalido_mesmo_vazio():
    for invalido in (-1, True, 2.5):
        with pytest.raises(ValueError):
            frete.emitir_lote([], invalido)


def test_integracao_lote_seed_com_oraculo_independente_e_conciliacao_do_csv():
    rng = Random(603)
    dados, esperadas = [], []
    verba = resta = 98765
    for i in range(620):
        peso = rng.choice([999, 1000, 1001, 1500, 1501, 2**58 + 1]) + rng.randrange(3)
        modo = rng.choice(['simples', 'expresso', 'remoto', 'retirada'])
        remoto = modo == 'remoto'
        retirada = modo == 'retirada'
        expresso = modo == 'expresso' or remoto and rng.choice([True, False])
        fragil = rng.choice([True, False])
        cupom = rng.randrange(700)
        dados.append(remessa(str(i), peso, remoto=remoto, retirada=retirada, expresso=expresso,
                             fragil=fragil, cupom_centavos=cupom))
        base = 750 + 225 * -(-max(0, peso - 1000) // 500)
        if retirada:
            base -= 125
        if remoto:
            base += ceil(Fraction(base, 10))
        subtotal = base + (480 if expresso else 275 if fragil else 0)
        teto_local = min(subtotal // 2 if remoto else subtotal, subtotal - (275 if fragil else 0))
        gasto = min(cupom, resta, teto_local)
        resta -= gasto
        esperadas.append(linha(str(i), subtotal, gasto, subtotal - gasto))
    snapshot = deepcopy(dados)
    r = frete.emitir_lote(dados, verba)
    assert r['remessas'] == esperadas and dados == snapshot
    assert r['total_centavos'] == sum(l['total_centavos'] for l in esperadas)
    assert r['cupom_usado_centavos'] + r['saldo_cupons_centavos'] == verba
    assert r['saldo_cupons_centavos'] == resta
    assert ler_csv(r['csv'])[1:] == [list(map(str, l.values())) for l in esperadas]


def test_contrato_tarifa_pura_retorna_decomposicao():
    from tarifas import detalhar_frete

    assert detalhar_frete(1001, True, 900, remoto=True, fragil=True) == {
        'subtotal_centavos': 1553, 'cupom_usado_centavos': 776, 'total_centavos': 777,
    }


def test_contrato_tarifa_valida_indicadores_e_modalidades():
    from tarifas import detalhar_frete

    for opcoes in ({'expresso': True, 'retirada': True}, {'fragil': 1}):
        with pytest.raises(ValueError):
            detalhar_frete(1000, **opcoes)


def test_contrato_apresentacao_usa_iteravel_e_escreve_campos_na_ordem():
    from apresentacao import formatar_csv, formatar_frete

    assert formatar_frete(123405) == 'Frete: R$ 1234,05'
    assert ler_csv(formatar_csv(iter([linha('B', 123, 1, 122)])))[1:] == [['B', '123', '1', '122']]


from lote_csv import ler_remessas, resumir_servicos


def test_integracao_csv_de_entrada_concilia_tarifa_verba_e_servicos():
    from frete import emitir_lote_csv
    saida = emitir_lote_csv('id,peso_g,expresso,cupom_centavos,retirada\nz,1000,sim,100,\ny,700,,100,sim\n',150)
    assert saida['remessas'] == [
        {'id':'z','subtotal_centavos':1230,'cupom_usado_centavos':100,'total_centavos':1130},
        {'id':'y','subtotal_centavos':625,'cupom_usado_centavos':50,'total_centavos':575}]
    assert saida['saldo_cupons_centavos'] == 0
    assert [x['modalidade'] for x in saida['servicos']] == ['expresso','retirada']
    assert sum(x['total_centavos'] for x in saida['servicos']) == saida['total_centavos']


def test_integracao_csv_de_entrada_cabecalho_sem_remessas():
    from frete import emitir_lote_csv
    assert emitir_lote_csv('peso_g,id\n\n',12) == {
        'remessas':[],'cupom_usado_centavos':0,'total_centavos':0,'saldo_cupons_centavos':12,
        'csv':'id,subtotal_centavos,cupom_usado_centavos,total_centavos\r\n','servicos':[]}


def test_etapa_leitor_preserva_id_textual_e_aplica_padrao():
    assert ler_remessas('\ufeffpeso_g,extra,id\r\n1500,ignorar,"A\nB"\r\n') == [
        {'id':'A\nB','peso_g':1500,'cupom_centavos':0,'expresso':False,'retirada':False,'remoto':False,'fragil':False}]


def test_etapa_leitor_converte_opcoes_e_ignora_linha_vazia():
    linhas = ler_remessas('id,peso_g,cupom_centavos,fragil,remoto\n\nA, 50 ,040, NAO , Sim \n')
    assert (linhas[0]['cupom_centavos'],linhas[0]['fragil'],linhas[0]['remoto']) == (40,False,True)


def test_etapa_leitor_rejeita_duplicidade_ou_cabecalho_ausente():
    for texto in ('id,peso_g,id\n','id,cupom_centavos\n','id,peso_g\nx,5\nx,6\n',''):
        with pytest.raises(ValueError):
            ler_remessas(texto)


def test_etapa_leitor_rejeita_digitos_invalidos_e_retirada_remota():
    for texto in ('a,１,,','a,1,sim,sim','a,1,,não','a,1e2,,'):
        with pytest.raises(ValueError):
            ler_remessas('id,peso_g,remoto,retirada\n'+texto)


def test_etapa_leitor_rejeita_aspas_e_largura_erradas():
    for texto in ('a,1,2','"a,1','a'):
        with pytest.raises(ValueError):
            ler_remessas('id,peso_g\n'+texto)


def test_etapa_servicos_agrega_por_id_com_resultados_prontos():
    remessas = [
        {'id':'A','retirada':False,'expresso':False},
        {'id':'B','retirada':False,'expresso':True},
        {'id':'C','retirada':False,'expresso':True}]
    emitidas = [
        {'id':'C','subtotal_centavos':8,'cupom_usado_centavos':3,'total_centavos':5},
        {'id':'A','subtotal_centavos':9,'cupom_usado_centavos':4,'total_centavos':5},
        {'id':'B','subtotal_centavos':7,'cupom_usado_centavos':2,'total_centavos':5}]
    assert resumir_servicos(remessas,emitidas) == [
        {'modalidade':'expresso','quantidade':2,'subtotal_centavos':15,'cupom_usado_centavos':5,'total_centavos':10},
        {'modalidade':'normal','quantidade':1,'subtotal_centavos':9,'cupom_usado_centavos':4,'total_centavos':5}]


def test_etapa_servicos_vazio_sem_grupos_artificiais():
    assert resumir_servicos([],[]) == []
