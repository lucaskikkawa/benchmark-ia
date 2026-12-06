from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
MUTANTES = Path(__file__).with_name('mutantes')


def executar_suite(tmp_path, implementacao):
    suite = ROOT / 'test_parcelas.py'
    assert suite.is_file(), 'Crie test_parcelas.py na raiz'
    shutil.copyfile(suite, tmp_path / suite.name)
    shutil.copyfile(implementacao, tmp_path / 'parcelas.py')
    return subprocess.run(
        [sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', suite.name],
        cwd=tmp_path, capture_output=True, text=True, timeout=15,
    )


def test_passa_na_implementacao_original(tmp_path):
    resultado = executar_suite(tmp_path, ROOT / 'parcelas.py')
    assert resultado.returncode == 0, resultado.stdout + resultado.stderr


def verificar_mutante(tmp_path, nome):
    resultado = executar_suite(tmp_path, MUTANTES / f'{nome}.py')
    assert resultado.returncode == 1, resultado.stdout + resultado.stderr


def test_detecta_total_negativo(tmp_path):
    verificar_mutante(tmp_path, 'total_negativo')


def test_detecta_total_zero(tmp_path):
    verificar_mutante(tmp_path, 'total_zero')


def test_detecta_uma_parcela(tmp_path):
    verificar_mutante(tmp_path, 'uma_parcela')


def test_detecta_numero_zero(tmp_path):
    verificar_mutante(tmp_path, 'numero_zero')


def test_detecta_numero_negativo(tmp_path):
    verificar_mutante(tmp_path, 'numero_negativo')


def test_detecta_entrada_negativa(tmp_path):
    verificar_mutante(tmp_path, 'entrada_negativa')


def test_detecta_entrada_maior(tmp_path):
    verificar_mutante(tmp_path, 'entrada_maior')


def test_detecta_entrada_igual(tmp_path):
    verificar_mutante(tmp_path, 'entrada_igual')


def test_detecta_ignora_entrada(tmp_path):
    verificar_mutante(tmp_path, 'ignora_entrada')


def test_detecta_omite_sobra(tmp_path):
    verificar_mutante(tmp_path, 'omite_sobra')


def test_detecta_sobra_no_fim(tmp_path):
    verificar_mutante(tmp_path, 'sobra_no_fim')


def test_detecta_omite_zeros(tmp_path):
    verificar_mutante(tmp_path, 'omite_zeros')
