from pathlib import Path
import os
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


def test_ordena_falta_e_sku(tmp_path):
    r = executar(tmp_path, estoque('Z,0,6\nB,1,5\nA,0,4\nC,5,6\n'))
    assert (r.returncode, r.stdout) == (0, 'Z,6\nA,4\nB,4\nC,1\n')


def test_filtra_igualdade_e_excesso(tmp_path):
    r = executar(tmp_path, estoque('A,6,6\nB,7,5\nC,0,0'))
    assert (r.returncode, r.stdout) == (0, '')


def test_limite_depois_de_ordenar(tmp_path):
    r = executar(tmp_path, estoque('B,1,2\nA,1,9\n'), '--limite', '1')
    assert (r.returncode, r.stdout) == (0, 'A,8\n')


def test_limite_zero(tmp_path):
    r = executar(tmp_path, estoque('A,0,4'), '--limite', '0')
    assert (r.returncode, r.stdout) == (0, '')


def test_limite_invalido(tmp_path):
    for limite in ('-1', 'dois'):
        erro(executar(tmp_path, estoque('A,1,7'), '--limite', limite))


def test_arquivo_ausente(tmp_path):
    erro(executar(tmp_path, None))


def test_cabecalho_invalido(tmp_path):
    erro(executar(tmp_path, 'produto,saldo,minimo\nA,1,2'))


def test_linha_invalida_impede_saida_parcial(tmp_path):
    for linha in ('B,0', 'B,0,3,extra', 'B,-1,4', 'B,0,dois', 'A,0,9', ',0,6'):
        erro(executar(tmp_path, estoque('A,0,9\n' + linha)))


def test_aspas_utf8_e_caminho_com_espaco(tmp_path):
    r = executar(tmp_path, estoque('"CAFÉ","2","4"\n'))
    assert (r.returncode, r.stdout) == (0, 'CAFÉ,2\n')


def test_arquivo_so_com_cabecalho(tmp_path):
    r = executar(tmp_path, estoque(''))
    assert (r.returncode, r.stdout) == (0, '')
