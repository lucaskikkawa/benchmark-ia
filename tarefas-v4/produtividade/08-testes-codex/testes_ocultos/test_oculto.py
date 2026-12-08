import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[1]
MUTANTES_DIR = Path(__file__).with_name('mutantes')
OBSERVADOR = """
import json
from pathlib import Path

relatorios = {}

def pytest_collection_modifyitems(config, items):
    filtro = Path('validos.json')
    if filtro.is_file():
        validos = set(json.loads(filtro.read_text()))
        descartados = [item for item in items if item.nodeid not in validos]
        items[:] = [item for item in items if item.nodeid in validos]
        config.hook.pytest_deselected(items=descartados)

def pytest_runtest_logreport(report):
    fases = relatorios.setdefault(report.nodeid, {})
    fases[report.when] = report.outcome

def pytest_sessionfinish(session):
    Path('resultados.json').write_text(json.dumps(relatorios))
"""



MODULOS = ('credito', 'distribuicao', 'parcelas')


def _executar(local, mutante=None, validos=None):
    for modulo in MODULOS:
        shutil.copy2(ROOT / f'{modulo}.py', local)
    arquivos = []
    for modulo in MODULOS:
        suite = ROOT / f'test_{modulo}.py'
        if suite.is_file():
            shutil.copy2(suite, local)
            arquivos.append(suite.name)
    if not arquivos:
        return None, set(), set()

    if mutante is not None:
        modulo = mutante.split('_', 1)[0]
        shutil.copyfile(MUTANTES_DIR / f'{mutante}.py', local / f'{modulo}.py')
        arquivo = f'test_{modulo}.py'
        arquivos = [arquivo] if arquivo in arquivos else []
        if not arquivos:
            return None, set(), set()

    (local / 'conftest.py').write_text(OBSERVADOR, encoding='utf-8')
    if validos is not None:
        (local / 'validos.json').write_text(json.dumps(sorted(validos)), encoding='utf-8')
    resultado = subprocess.run(
        [sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', *arquivos],
        cwd=local, capture_output=True, text=True, timeout=20,
    )
    relatorio = local / 'resultados.json'
    fases = json.loads(relatorio.read_text()) if relatorio.is_file() else {}
    falharam = {nodeid for nodeid, r in fases.items() if 'failed' in r.values()}
    passaram = {nodeid for nodeid, r in fases.items()
                if all(r.get(fase) == 'passed' for fase in ('setup', 'call', 'teardown'))}
    return resultado, passaram, falharam


@pytest.fixture(scope='session')
def execucao_original(tmp_path_factory):
    return _executar(tmp_path_factory.mktemp('original'))


def _verificar(tmp_path, execucao_original, nome):
    original, validos, _ = execucao_original
    assert original is not None and validos
    resultado, _, falharam = _executar(tmp_path, nome, validos)
    assert resultado is not None and falharam & validos, f'Mutante {nome} sobreviveu.'


def test_suite_passa_no_original(execucao_original):
    resultado, passaram, falharam = execucao_original
    assert resultado is not None, 'Entregue as três suítes de testes.'
    assert resultado.returncode == 0 and passaram and not falharam, resultado.stdout + resultado.stderr


def test_etapa_credito_entrada_negativa(tmp_path, execucao_original):
    _verificar(tmp_path, execucao_original, 'credito_entrada_negativa')


def test_etapa_credito_entrada_integral(tmp_path, execucao_original):
    _verificar(tmp_path, execucao_original, 'credito_entrada_integral')


def test_etapa_credito_resto_inteiro(tmp_path, execucao_original):
    _verificar(tmp_path, execucao_original, 'credito_resto_inteiro')


def test_etapa_credito_multiplo_ignorado(tmp_path, execucao_original):
    _verificar(tmp_path, execucao_original, 'credito_multiplo_ignorado')


def test_etapa_distribuicao_inverte_padrao(tmp_path, execucao_original):
    _verificar(tmp_path, execucao_original, 'distribuicao_inverte_padrao')


def test_etapa_distribuicao_omite_sobra(tmp_path, execucao_original):
    _verificar(tmp_path, execucao_original, 'distribuicao_omite_sobra')


def test_etapa_distribuicao_carencia_no_final(tmp_path, execucao_original):
    _verificar(tmp_path, execucao_original, 'distribuicao_carencia_no_final')


def test_etapa_distribuicao_numero_zero(tmp_path, execucao_original):
    _verificar(tmp_path, execucao_original, 'distribuicao_numero_zero')


def test_integracao_parcelas_omite_entrada(tmp_path, execucao_original):
    _verificar(tmp_path, execucao_original, 'parcelas_omite_entrada')


def test_integracao_parcelas_omite_multiplo_saida(tmp_path, execucao_original):
    _verificar(tmp_path, execucao_original, 'parcelas_omite_multiplo_saida')


def test_integracao_parcelas_valida_teto_em_unidades(tmp_path, execucao_original):
    _verificar(tmp_path, execucao_original, 'parcelas_valida_teto_em_unidades')


def test_integracao_parcelas_teto_estrito(tmp_path, execucao_original):
    _verificar(tmp_path, execucao_original, 'parcelas_teto_estrito')


def test_integracao_parcelas_omite_carencia(tmp_path, execucao_original):
    _verificar(tmp_path, execucao_original, 'parcelas_omite_carencia')


def test_integracao_parcelas_omite_direcao(tmp_path, execucao_original):
    _verificar(tmp_path, execucao_original, 'parcelas_omite_direcao')


def test_integracao_parcelas_omite_zeros(tmp_path, execucao_original):
    _verificar(tmp_path, execucao_original, 'parcelas_omite_zeros')


def test_integracao_parcelas_perde_precisao(tmp_path, execucao_original):
    _verificar(tmp_path, execucao_original, 'parcelas_perde_precisao')


def test_integracao_parcelas_teto_negativo(tmp_path, execucao_original):
    _verificar(tmp_path, execucao_original, 'parcelas_teto_negativo')
