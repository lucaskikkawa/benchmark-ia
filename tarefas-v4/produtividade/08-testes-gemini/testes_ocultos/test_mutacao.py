import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[1]
MUTANTES_DIR = Path(__file__).with_name("mutantes")
MODULOS_ORIGINAIS = ("validacao.py", "classificador.py", "fila.py")

OBSERVADOR = """
import json
from pathlib import Path

coletados = []
relatorios = {}
erros_coleta = []

def pytest_collection_modifyitems(config, items):
    coletados.extend(item.nodeid for item in items)
    filtro = Path("_validos_mutacao.json")
    if filtro.is_file():
        validos = set(json.loads(filtro.read_text(encoding="utf-8")))
        descartados = [item for item in items if item.nodeid not in validos]
        items[:] = [item for item in items if item.nodeid in validos]
        if descartados:
            config.hook.pytest_deselected(items=descartados)

def pytest_collectreport(report):
    if report.failed:
        erros_coleta.append(report.nodeid)

def pytest_runtest_logreport(report):
    fases = relatorios.setdefault(report.nodeid, {})
    fases[report.when] = report.outcome

def pytest_sessionfinish(session):
    Path("_resultados_mutacao.json").write_text(
        json.dumps(
            {
                "coletados": coletados,
                "relatorios": relatorios,
                "erros_coleta": erros_coleta,
            }
        ),
        encoding="utf-8",
    )
"""


def _modulo_do_mutante(nome_mutante: str) -> str:
    for modulo in MODULOS_ORIGINAIS:
        prefixo = modulo.removesuffix(".py")
        if f"_{prefixo}_" in nome_mutante:
            return modulo
    raise ValueError(f"Não foi possível identificar o módulo alvo de {nome_mutante}")


MUTANTES = [
    (p.name, _modulo_do_mutante(p.name))
    for p in sorted(MUTANTES_DIR.glob("m*.py"))
]


def _executar(local: Path, substituicoes: dict[str, Path] | None = None, *,
              invalidos: set[str] | None = None, validos: set[str] | None = None,
              arquivo_alvo: str | None = None):
    suite = ROOT / "tests"
    if not suite.is_dir():
        return {
            "resultado": None,
            "passaram": set(),
            "falharam": set(),
            "invalidos": set(),
            "erros_coleta": [],
            "timeout": False,
        }

    for modulo in MODULOS_ORIGINAIS:
        origem = (substituicoes or {}).get(modulo, ROOT / modulo)
        shutil.copy2(origem, local / modulo)

    shutil.copytree(
        suite,
        local / suite.name,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    (local / "_obs_mutacao.py").write_text(OBSERVADOR, encoding="utf-8")

    cmd = [
        sys.executable,
        "-m",
        "pytest",
        "-q",
        "-rA",
        "-p",
        "no:cacheprovider",
        "-p",
        "_obs_mutacao",
    ]
    if invalidos is not None and len(invalidos) <= 200:
        for nodeid in sorted(invalidos):
            cmd.extend(["--deselect", nodeid])
    elif validos is not None:
        (local / "_validos_mutacao.json").write_text(
            json.dumps(sorted(validos)), encoding="utf-8"
        )
    alvo = f"{suite.name}/{arquivo_alvo}" if arquivo_alvo else suite.name
    if not (local / alvo).exists():
        return {"resultado": None, "passaram": set(), "falharam": set(),
                "invalidos": set(), "erros_coleta": [], "timeout": False}
    cmd.append(alvo)

    env = os.environ.copy()
    env["PYTHONPATH"] = str(local) + (
        os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else ""
    )

    try:
        resultado = subprocess.run(
            cmd,
            cwd=local,
            env=env,
            capture_output=True,
            text=True,
            timeout=20,
        )
    except subprocess.TimeoutExpired:
        return {
            "resultado": None,
            "passaram": set(),
            "falharam": set(),
            "invalidos": set(),
            "erros_coleta": [],
            "timeout": True,
        }

    relatorio = local / "_resultados_mutacao.json"
    if relatorio.is_file():
        dados = json.loads(relatorio.read_text(encoding="utf-8"))
    else:
        dados = {"coletados": [], "relatorios": {}, "erros_coleta": []}

    coletados = set(dados.get("coletados", []))
    fases = dados.get("relatorios", {})
    erros_coleta = dados.get("erros_coleta", [])

    falharam = {nodeid for nodeid, r in fases.items() if "failed" in r.values()}
    passaram = {
        nodeid
        for nodeid, r in fases.items()
        if all(r.get(fase) == "passed" for fase in ("setup", "call", "teardown"))
    }
    if erros_coleta or resultado.returncode == 2:
        passaram = set()

    invalidos_calc = (coletados - passaram) | falharam
    return {
        "resultado": resultado,
        "passaram": passaram,
        "falharam": falharam,
        "invalidos": invalidos_calc,
        "erros_coleta": erros_coleta,
        "timeout": False,
    }


@pytest.fixture(scope="session")
def execucao_original(tmp_path_factory):
    return _executar(tmp_path_factory.mktemp("original"))


def test_suite_passa_no_original(execucao_original):
    assert not execucao_original["timeout"], "Execução da suíte no código original excedeu o timeout de 20s"
    resultado = execucao_original["resultado"]
    assert resultado is not None, "Crie a suíte de testes no diretório tests/"
    assert not execucao_original["erros_coleta"], (
        f"Erros de coleta na suíte original: {execucao_original['erros_coleta']}\n"
        f"{resultado.stdout}\n{resultado.stderr}"
    )
    assert (
        resultado.returncode == 0
        and execucao_original["passaram"]
        and not execucao_original["falharam"]
    ), f"A suíte falhou no código original (rc={resultado.returncode}):\n{resultado.stdout}\n{resultado.stderr}"


@pytest.mark.parametrize("nome_mutante,modulo_alvo", MUTANTES, ids=[m[0] for m in MUTANTES])
def test_suite_mata_mutante(tmp_path, execucao_original, nome_mutante, modulo_alvo):
    validos = execucao_original["passaram"]
    invalidos = execucao_original["invalidos"]
    assert validos, "Nenhum teste válido no código original; nenhum mutante pode ser morto"

    numero = int(nome_mutante[1:3])
    modulo = Path(modulo_alvo).stem
    arquivo_alvo = f"test_{modulo}.py" if numero <= 10 or numero in (12, 13) else None

    mutante = MUTANTES_DIR / nome_mutante
    exec_mut = _executar(
        tmp_path,
        substituicoes={modulo_alvo: mutante},
        invalidos=invalidos,
        validos=validos,
        arquivo_alvo=arquivo_alvo,
    )
    assert not exec_mut["timeout"], f"Timeout (20s) ao executar suíte contra o mutante {nome_mutante}"
    resultado = exec_mut["resultado"]
    assert resultado is not None, "Diretório tests/ ausente"
    assert resultado.returncode == 1 and (exec_mut["falharam"] & validos), (
        f"Mutante {nome_mutante} ({modulo_alvo}) sobreviveu aos testes válidos "
        f"(rc={resultado.returncode}).\nstdout:\n{resultado.stdout}\nstderr:\n{resultado.stderr}"
    )
