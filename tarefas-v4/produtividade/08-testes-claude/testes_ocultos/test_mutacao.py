"""Avalia a suíte tests/ escrita pelo modelo via mutation testing, com pontuação proporcional.

(a) a suíte roda UMA vez contra o projeto correto (MODULOS) e o resultado é coletado por teste;
    testes do modelo que falham (ou dão erro) no módulo correto são INVÁLIDOS e desconsiderados;
(b) test_suite_passa_no_original: passa se nenhum teste do modelo falhar no correto e houver
    pelo menos 1 teste válido (é o "um erro" pelos testes inválidos);
(c) cada mutante "mNN__<modulo>__<bug>.py" é uma cópia de <modulo>.py com 1 bug; o projeto é
    copiado com esse módulo trocado e o teste passa se ALGUM teste válido da suíte do modelo
    falhar (mutante morto). Sem testes válidos, nada é morto.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

AQUI = Path(__file__).resolve().parent
DIR_TRABALHO = AQUI.parent
MODULOS = ("precos", "pedidos", "assentos", "bilheteria")
TESTES_MODELO = DIR_TRABALHO / "tests"
MUTANTES = sorted((AQUI / "mutantes").glob("m*.py"))
TIMEOUT_S = 60

# Plugin carregado na suíte do modelo: grava o resultado de cada teste (nodeid) num JSON.
PLUGIN = '''
import json, os

_resultados = {}


def pytest_collectreport(report):
    if report.failed:
        _resultados["<coleta> " + report.nodeid] = "erro"


def pytest_runtest_logreport(report):
    if report.failed:
        _resultados[report.nodeid] = "falhou"
    elif report.when == "call" and report.nodeid not in _resultados:
        _resultados[report.nodeid] = report.outcome


def pytest_sessionfinish(session, exitstatus):
    with open(os.environ["RESULTADOS_SUITE"], "w", encoding="utf-8") as arquivo:
        json.dump(_resultados, arquivo)
'''


def rodar_suite(mutante: Path | None, destino: Path, desmarcar=()) -> dict | None:
    """Copia a suíte do modelo e o projeto (com o módulo do `mutante` trocado, se houver) para
    `destino`, roda pytest e devolve {nodeid: "passed" | "skipped" | "falhou" | "erro"};
    None em timeout."""
    shutil.copytree(TESTES_MODELO, destino / "tests", ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    for modulo in MODULOS:
        shutil.copy(DIR_TRABALHO / f"{modulo}.py", destino / f"{modulo}.py")
    if mutante is not None:
        shutil.copy(mutante, destino / f"{mutante.stem.split('__')[1]}.py")
    (destino / "_coleta_resultados.py").write_text(PLUGIN, encoding="utf-8")
    saida = destino / "_resultados.json"
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=str(destino), RESULTADOS_SUITE=str(saida))
    comando = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "_coleta_resultados",
               "--continue-on-collection-errors", "tests"]
    for nodeid in desmarcar:
        comando += ["--deselect", nodeid]
    try:
        subprocess.run(comando, cwd=destino, capture_output=True, text=True, timeout=TIMEOUT_S, env=env)
    except subprocess.TimeoutExpired:
        return None
    if not saida.exists():
        return None
    return json.loads(saida.read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def original(tmp_path_factory):
    """Resultado da suíte no módulo correto (rodada uma vez): (válidos, inválidos)."""
    if not TESTES_MODELO.is_dir() or not list(TESTES_MODELO.rglob("test_*.py")):
        return [], ["<sem tests/test_*.py>"]
    resultados = rodar_suite(None, tmp_path_factory.mktemp("original"))
    if resultados is None:
        return [], ["<timeout no módulo correto>"]
    validos = [n for n, r in resultados.items() if r == "passed"]
    invalidos = [n for n, r in resultados.items() if r in ("falhou", "erro")]
    return validos, invalidos


def test_suite_passa_no_original(original):
    validos, invalidos = original
    assert not invalidos, f"testes que falham no módulo correto (desconsiderados): {invalidos[:20]}"
    assert validos, "nenhum teste válido"


@pytest.mark.parametrize("mutante", MUTANTES, ids=[m.stem for m in MUTANTES])
def test_mutante_morto(mutante, original, tmp_path):
    validos, invalidos = original
    if not validos:
        pytest.fail("nenhum teste válido na suíte; mutante não pode ser considerado morto")
    desmarcar = [n for n in invalidos if not n.startswith("<")]
    # sem -x: um arquivo com erro de coleta contaria como a primeira falha e interromperia tudo
    resultados = rodar_suite(mutante, tmp_path, desmarcar=desmarcar)
    assert resultados is not None, "timeout rodando a suíte no mutante"
    falharam = [n for n in validos if resultados.get(n) in ("falhou", "erro")]
    assert falharam, "mutante sobreviveu: nenhum teste válido falhou"
