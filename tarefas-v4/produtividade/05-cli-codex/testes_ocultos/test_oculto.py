from pathlib import Path
import json
import os

import pytest

from compras import planejar
from estoque_csv import inteiro, ler_estoque
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]


def executar(tmp_path, linhas, *args):
    arquivo = tmp_path / 'estoque diário.csv'
    if linhas is not None:
        arquivo.write_text(linhas, encoding='utf-8')
    return subprocess.run([sys.executable, 'reposicao.py', str(arquivo), *args],
                          cwd=ROOT, capture_output=True, encoding='utf-8',
                          env={**os.environ, 'PYTHONUTF8': '1'})


def estoque(linhas):
    return 'sku,saldo,minimo\n' + linhas


def erro(resultado):
    assert resultado.returncode == 2
    assert resultado.stderr.strip()
    assert resultado.stdout == ''


def test_integracao_ordena_falta_e_sku(tmp_path):
    r = executar(tmp_path, estoque('Z,0,6\nB,1,5\nA,0,4\nC,5,6\n'))
    assert (r.returncode, r.stdout) == (0, 'Z,6\nA,4\nB,4\nC,1\n')



def test_integracao_limite_depois_de_ordenar(tmp_path):
    r = executar(tmp_path, estoque('B,1,2\nA,1,9\n'), '--limite', '1')
    assert (r.returncode, r.stdout) == (0, 'A,8\n')


def test_integracao_arquivo_ausente(tmp_path):
    erro(executar(tmp_path, None))



def test_integracao_linha_invalida_impede_saida_parcial(tmp_path):
    for linha in ('B,0', 'B,0,3,extra', 'B,-1,4', 'B,0,dois', 'A,0,9', ',0,6'):
        erro(executar(tmp_path, estoque('A,0,9\n' + linha)))



def test_integracao_multiplo_nao_altera_criterio_de_ordenacao(tmp_path):
    r = executar(tmp_path, estoque('A,0,5\nB,0,6\nC,3,3'), '--multiplo', '4')
    assert (r.returncode, r.stdout) == (0, 'B,8\nA,8\n')


def test_integracao_orcamento_compra_parcial_em_lotes_e_descarta_sobra(tmp_path):
    r = executar(tmp_path, estoque('A,0,5\nB,0,6\nC,0,4'), '--multiplo', '4', '--orcamento', '15')
    assert (r.returncode, r.stdout) == (0, 'B,8\nA,4\n')


def test_integracao_orcamento_gerado_com_seed(tmp_path):
    from random import Random
    rng = Random(505)
    faltas = [(f'Á{i:03}', rng.randrange(1, 70)) for i in range(250)]
    rng.shuffle(faltas)
    r = executar(tmp_path, estoque(''.join(f'{sku},000,{q}\n' for sku, q in faltas)),
                 '--multiplo', '007', '--orcamento', '7521', '--limite', '500')
    assert r.returncode == 0
    capacidades = dict(faltas)
    restantes = 7521 // 7
    esperado = []
    for sku in sorted(capacidades, key=lambda sku: (-capacidades[sku], sku)):
        lotes = min(restantes, len(range(0, capacidades[sku], 7)))
        if lotes:
            esperado.append(f'{sku},{lotes * 7}')
        restantes -= lotes
    assert r.stdout.splitlines() == esperado

def test_integracao_escape_csv_bom_e_prefixo_antes_do_orcamento(tmp_path):
    import csv
    r = executar(tmp_path, '\ufeff' + estoque('Z,0,900\n"Á,a""z",0,7\n"Á,b",0,2\n'),
                 '--prefixo', 'Á,', '--multiplo', '3', '--orcamento', '7', '--limite', '1')
    assert r.returncode == 0
    assert list(csv.reader(r.stdout.splitlines())) == [['Á,a"z', '6']]


def item(sku, minimo, multiplo=1, saldo=0):
    return dict(sku=sku, saldo=saldo, minimo=minimo, multiplo=multiplo)


def test_integracao_json_continua_quando_lote_grande_nao_cabe(tmp_path):
    r = executar(tmp_path, 'sku,saldo,minimo,multiplo\nA,0,20,12\nB,0,5,2\n',
                 '--orcamento', '7', '--formato', 'json', '--limite', '1')
    assert r.returncode == 0
    assert json.loads(r.stdout) == {
        'itens': [dict(sku='B', falta=5, quantidade=6)], 'comprado': 6, 'saldo_orcamento': 1,
    }


def test_integracao_csv_usa_mmc_e_valida_opcoes_unicas(tmp_path):
    dados = 'sku,saldo,minimo,multiplo\nA,0,8,6\nA1,0,19,3'
    r = executar(tmp_path, dados, '--multiplo', '4', '--prefixo', 'A', '--limite', '2')
    assert (r.returncode, r.stdout) == (0, 'A1,24\nA,12\n')
    erro(executar(tmp_path, dados, '--formato', 'csv', '--formato', 'json'))


def test_leitor_formato_herdado_e_bom(tmp_path):
    arquivo = tmp_path / 'itens.csv'
    arquivo.write_text('\ufeffsku,saldo,minimo\n"É,1",001,12\n', encoding='utf-8')
    assert ler_estoque(arquivo) == [item('É,1', 12, saldo=1)]


def test_leitor_validacao_posterior_de_duplicata(tmp_path):
    arquivo = tmp_path / 'itens.csv'
    arquivo.write_text('sku,saldo,minimo,multiplo\nA,0,10,3\nA,1,10,3', encoding='utf-8')
    with pytest.raises(ValueError):
        ler_estoque(arquivo)


def test_leitor_cabecalho_e_csv_malformado(tmp_path):
    arquivo = tmp_path / 'itens.csv'
    for dados in ('sku,minimo,saldo\nA,3,2', 'sku,saldo,minimo\n"A,3,2',
                  'sku,saldo,minimo,multiplo\nA,3,2,0'):
        arquivo.write_text(dados, encoding='utf-8')
        with pytest.raises(ValueError):
            ler_estoque(arquivo)


def test_leitor_inteiro_ascii_inclui_zeros_a_esquerda():
    assert inteiro('000090') == 90
    for valor in ('١', '+1', ' 1', '1_0', ''):
        with pytest.raises(ValueError):
            inteiro(valor)


def test_compras_limite_conta_itens_depois_do_pulo():
    r = planejar([item('A', 9, 7), item('B', 3, 2), item('C', 2)], limite=1, orcamento=4)
    assert r['itens'] == [dict(sku='B', falta=3, quantidade=4)]


def test_compras_mmc_quando_multiplo_local_nao_divide_o_global():
    assert planejar([item('a', 13, 6)], multiplo=8)['itens'] == [dict(sku='a', falta=13, quantidade=24)]


def test_compras_prefixo_literal_antes_de_orcamento():
    r = planejar([item('É-A', 9), item('é-A', 12)], orcamento=6, prefixo='É')
    assert r['itens'] == [dict(sku='É-A', falta=9, quantidade=6)]
    assert r['saldo_orcamento'] == 0


def test_compras_com_quantidade_grande_exata():
    n = 2**60 + 1
    r = planejar([item('A', n, 3)], multiplo=5)
    assert r['comprado'] == n + (-n) % 15
    assert r['saldo_orcamento'] is None


def test_compras_limite_zero_preserva_snapshot():
    dados = [item('a', 9, 2)]
    assert planejar(dados, limite=0, orcamento=18) == dict(itens=[], comprado=0, saldo_orcamento=18)
    assert dados == [item('a', 9, 2)]


def test_compras_falta_e_sku_antecedem_arredondamento():
    r = planejar([item('z', 7), item('A', 5), item('B', 7)], multiplo=4)
    assert [x['sku'] for x in r['itens']] == ['B', 'z', 'A']
    assert [x['quantidade'] for x in r['itens']] == [8, 8, 8]
