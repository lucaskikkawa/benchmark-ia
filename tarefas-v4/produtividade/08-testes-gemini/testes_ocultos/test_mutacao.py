from pathlib import Path
import shutil
import subprocess
import sys
import pytest

RAIZ = Path(__file__).resolve().parent.parent
MUTANTES_DIR = Path(__file__).resolve().parent / "mutantes"
MUTANTES = sorted(p.name for p in MUTANTES_DIR.glob("m*.py"))


def _rodar_suite_contra(tmp_path: Path, arquivo_triagem: Path) -> subprocess.CompletedProcess:
    tests_src = RAIZ / "tests"
    assert tests_src.is_dir(), "Pasta tests/ não encontrada na raiz do projeto"
    work = tmp_path / "exec"
    work.mkdir(parents=True, exist_ok=True)
    shutil.copy2(arquivo_triagem, work / "triagem.py")
    shutil.copytree(tests_src, work / "tests")
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"],
        cwd=work,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=20,
    )


def test_suite_passa_no_original(tmp_path):
    original = RAIZ / "triagem.py"
    assert original.is_file(), "triagem.py original não encontrado"
    res = _rodar_suite_contra(tmp_path, original)
    assert res.returncode == 0, f"Suíte falhou no código original:\n{res.stdout}\n{res.stderr}"


@pytest.mark.parametrize("nome_mutante", MUTANTES)
def test_suite_mata_mutante(tmp_path, nome_mutante):
    mut_path = MUTANTES_DIR / nome_mutante
    res = _rodar_suite_contra(tmp_path, mut_path)
    assert res.returncode == 1, (
        f"Mutante {nome_mutante} não foi morto (rc={res.returncode}, esperado 1).\n"
        f"stdout:\n{res.stdout}\nstderr:\n{res.stderr}"
    )
