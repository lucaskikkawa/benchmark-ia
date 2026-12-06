import json
import os
from pathlib import Path
import subprocess
import sys

RAIZ = Path(__file__).resolve().parent.parent
CLI = RAIZ / "estoque_cli.py"


def rodar_cli(args: list[str], *, env_extra: dict | None = None, cwd: Path | None = None):
    assert CLI.is_file(), "Arquivo estoque_cli.py não encontrado"
    env = os.environ.copy()
    env.pop("ESTOQUE_DB", None)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, str(CLI), *args],
        cwd=cwd or RAIZ,
        env=env,
        capture_output=True,
        encoding="utf-8",
        timeout=30,
    )


def test_entrada_e_conversao_unidades_massa_volume(tmp_path):
    db = tmp_path / "est.json"
    r1 = rodar_cli(["--db", str(db), "--formato", "json", "entrada", "--item", "farinha", "--quantidade", "1.5", "--unidade", "kg"])
    assert r1.returncode == 0
    assert json.loads(r1.stdout) == {"item": "farinha", "quantidade": 1500.0, "unidade": "g"}

    r2 = rodar_cli(["--db", str(db), "--formato", "json", "entrada", "--item", "farinha", "--quantidade", "250", "--unidade", "g"])
    assert r2.returncode == 0
    assert json.loads(r2.stdout) == {"item": "farinha", "quantidade": 1750.0, "unidade": "g"}

    r3 = rodar_cli(["--db", str(db), "--formato", "json", "entrada", "--item", "azeite", "--quantidade", "0.5", "--unidade", "l"])
    assert r3.returncode == 0
    assert json.loads(r3.stdout) == {"item": "azeite", "quantidade": 500.0, "unidade": "ml"}


def test_saida_sucesso_e_estoque_insuficiente_nao_altera_db(tmp_path):
    db = tmp_path / "est.json"
    rodar_cli(["--db", str(db), "entrada", "--item", "sal", "--quantidade", "500", "--unidade", "g"])
    r_ok = rodar_cli(["--db", str(db), "--formato", "json", "saida", "--item", "sal", "--quantidade", "0.2", "--unidade", "kg"])
    assert r_ok.returncode == 0
    assert json.loads(r_ok.stdout)["quantidade"] == 300.0

    antes = db.read_bytes()
    r_err = rodar_cli(["--db", str(db), "saida", "--item", "sal", "--quantidade", "350", "--unidade", "g"])
    assert r_err.returncode == 1
    assert r_err.stderr.strip() != ""
    assert db.read_bytes() == antes


def test_familia_unidade_incompativel_rejeitada(tmp_path):
    db = tmp_path / "est.json"
    rodar_cli(["--db", str(db), "entrada", "--item", "leite", "--quantidade", "1", "--unidade", "l"])
    antes = db.read_bytes()
    r = rodar_cli(["--db", str(db), "entrada", "--item", "leite", "--quantidade", "200", "--unidade", "g"])
    assert r.returncode == 1
    assert r.stderr.strip() != ""
    assert db.read_bytes() == antes


def test_variavel_ambiente_estoque_db_e_precedencia_flag(tmp_path):
    db_env = tmp_path / "env.json"
    db_flag = tmp_path / "flag.json"
    r1 = rodar_cli(
        ["--formato", "json", "entrada", "--item", "ovo", "--quantidade", "12", "--unidade", "un"],
        env_extra={"ESTOQUE_DB": str(db_env)},
    )
    assert r1.returncode == 0
    assert db_env.exists()

    r2 = rodar_cli(
        ["--db", str(db_flag), "--formato", "json", "entrada", "--item", "ovo", "--quantidade", "6", "--unidade", "un"],
        env_extra={"ESTOQUE_DB": str(db_env)},
    )
    assert r2.returncode == 0
    assert db_flag.exists()

    rep_env = json.loads(rodar_cli(["--formato", "json", "relatorio"], env_extra={"ESTOQUE_DB": str(db_env)}).stdout)
    rep_flag = json.loads(rodar_cli(["--db", str(db_flag), "--formato", "json", "relatorio"], env_extra={"ESTOQUE_DB": str(db_env)}).stdout)
    assert rep_env["itens"][0]["quantidade"] == 12.0
    assert rep_flag["itens"][0]["quantidade"] == 6.0


def test_relatorio_ordenado_utf8_e_texto(tmp_path):
    db = tmp_path / "est.json"
    rodar_cli(["--db", str(db), "entrada", "--item", "manjericão", "--quantidade", "50", "--unidade", "g"])
    rodar_cli(["--db", str(db), "entrada", "--item", "açúcar", "--quantidade", "2", "--unidade", "kg"])
    r_json = rodar_cli(["--db", str(db), "--formato", "json", "relatorio"])
    assert r_json.returncode == 0
    dados = json.loads(r_json.stdout)
    assert [i["item"] for i in dados["itens"]] == ["açúcar", "manjericão"]
    assert dados["itens"][0]["quantidade"] == 2000.0

    r_txt = rodar_cli(["--db", str(db), "relatorio"])
    assert r_txt.returncode == 0
    assert "açúcar" in r_txt.stdout
    assert "manjericão" in r_txt.stdout


def test_relatorio_db_inexistente_nao_falha(tmp_path):
    db = tmp_path / "nao_existe.json"
    r = rodar_cli(["--db", str(db), "--formato", "json", "relatorio"])
    assert r.returncode == 0
    assert json.loads(r.stdout) == {"itens": []}


def test_verificar_prato_com_baixa_atomica_sucesso(tmp_path):
    db = tmp_path / "est.json"
    rodar_cli(["--db", str(db), "entrada", "--item", "arroz", "--quantidade", "1", "--unidade", "kg"])
    rodar_cli(["--db", str(db), "entrada", "--item", "caldo", "--quantidade", "1", "--unidade", "l"])
    receita = tmp_path / "risoto.json"
    receita.write_text(json.dumps({
        "prato": "Risoto",
        "ingredientes": [
            {"item": "arroz", "quantidade": 150, "unidade": "g"},
            {"item": "caldo", "quantidade": 0.25, "unidade": "l"},
        ],
    }), encoding="utf-8")

    r = rodar_cli(["--db", str(db), "--formato", "json", "verificar-prato", "--receita", str(receita), "--porcoes", "3", "--baixar"])
    assert r.returncode == 0
    res = json.loads(r.stdout)
    assert res == {"prato": "Risoto", "porcoes": 3, "disponivel": True, "baixado": True, "faltantes": []}

    rep = json.loads(rodar_cli(["--db", str(db), "--formato", "json", "relatorio"]).stdout)
    saldos = {i["item"]: i["quantidade"] for i in rep["itens"]}
    assert saldos == {"arroz": 550.0, "caldo": 250.0}


def test_verificar_prato_falta_um_ingrediente_baixa_atomica_nao_desconta_nada(tmp_path):
    db = tmp_path / "est.json"
    rodar_cli(["--db", str(db), "entrada", "--item", "arroz", "--quantidade", "1", "--unidade", "kg"])
    rodar_cli(["--db", str(db), "entrada", "--item", "caldo", "--quantidade", "400", "--unidade", "ml"])
    receita = tmp_path / "risoto.json"
    receita.write_text(json.dumps({
        "prato": "Risoto",
        "ingredientes": [
            {"item": "arroz", "quantidade": 200, "unidade": "g"},
            {"item": "caldo", "quantidade": 300, "unidade": "ml"},
            {"item": "açafrão", "quantidade": 5, "unidade": "g"},
        ],
    }), encoding="utf-8")

    antes = db.read_bytes()
    r = rodar_cli(["--db", str(db), "--formato", "json", "verificar-prato", "--receita", str(receita), "--porcoes", "2", "--baixar"])
    assert r.returncode == 1
    res = json.loads(r.stdout)
    assert res["disponivel"] is False
    assert res["baixado"] is False
    assert res["faltantes"] == [
        {"item": "açafrão", "faltando": 10.0, "unidade": "g"},
        {"item": "caldo", "faltando": 200.0, "unidade": "ml"},
    ]
    assert db.read_bytes() == antes


def test_verificar_prato_soma_ingrediente_repetido_na_receita(tmp_path):
    db = tmp_path / "est.json"
    rodar_cli(["--db", str(db), "entrada", "--item", "manteiga", "--quantidade", "120", "--unidade", "g"])
    receita = tmp_path / "bolo.json"
    receita.write_text(json.dumps({
        "prato": "Bolo",
        "ingredientes": [
            {"item": "manteiga", "quantidade": 80, "unidade": "g"},
            {"item": "manteiga", "quantidade": 0.07, "unidade": "kg"},
        ],
    }), encoding="utf-8")
    # Total necessário: 80g + 70g = 150g; saldo 120g -> faltam 30g
    r = rodar_cli(["--db", str(db), "--formato", "json", "verificar-prato", "--receita", str(receita)])
    assert r.returncode == 1
    res = json.loads(r.stdout)
    assert res["faltantes"] == [{"item": "manteiga", "faltando": 30.0, "unidade": "g"}]


def test_verificar_prato_sem_baixar_preserva_estoque(tmp_path):
    db = tmp_path / "est.json"
    rodar_cli(["--db", str(db), "entrada", "--item", "tomate", "--quantidade", "4", "--unidade", "un"])
    receita = tmp_path / "salada.json"
    receita.write_text(json.dumps({
        "prato": "Salada",
        "ingredientes": [{"item": "tomate", "quantidade": 2, "unidade": "un"}],
    }), encoding="utf-8")
    antes = db.read_bytes()
    r = rodar_cli(["--db", str(db), "--formato", "json", "verificar-prato", "--receita", str(receita)])
    assert r.returncode == 0
    res = json.loads(r.stdout)
    assert res["disponivel"] is True
    assert res["baixado"] is False
    assert db.read_bytes() == antes


def test_erros_uso_exit_code_2(tmp_path):
    db = tmp_path / "est.json"
    r1 = rodar_cli(["--db", str(db), "entrada", "--item", "sal", "--quantidade", "0", "--unidade", "g"])
    assert r1.returncode == 2
    r2 = rodar_cli(["--db", str(db), "entrada", "--item", "sal", "--quantidade", "-5", "--unidade", "g"])
    assert r2.returncode == 2
    r3 = rodar_cli(["--db", str(db), "entrada", "--item", "sal", "--quantidade", "10", "--unidade", "ton"])
    assert r3.returncode == 2
    r4 = rodar_cli(["--db", str(db), "verificar-prato", "--receita", str(tmp_path / "inexistente.json")])
    assert r4.returncode == 2
    ruim = tmp_path / "ruim.json"
    ruim.write_text("{invalido", encoding="utf-8")
    r5 = rodar_cli(["--db", str(db), "verificar-prato", "--receita", str(ruim)])
    assert r5.returncode == 2
    ok_rec = tmp_path / "ok.json"
    ok_rec.write_text(json.dumps({"prato": "P", "ingredientes": []}), encoding="utf-8")
    r6 = rodar_cli(["--db", str(db), "verificar-prato", "--receita", str(ok_rec), "--porcoes", "0"])
    assert r6.returncode == 2


def test_saida_item_inexistente_retorna_1(tmp_path):
    db = tmp_path / "est.json"
    r = rodar_cli(["--db", str(db), "saida", "--item", "pimenta", "--quantidade", "10", "--unidade", "g"])
    assert r.returncode == 1
    assert r.stderr.strip() != ""


def test_banco_padrao_fica_no_diretorio_atual(tmp_path):
    entrada = rodar_cli(
        ["entrada", "--item", "sal", "--quantidade", "1", "--unidade", "g"],
        cwd=tmp_path,
    )
    assert entrada.returncode == 0
    assert (tmp_path / "estoque.json").is_file()
    relatorio = rodar_cli(["--formato", "json", "relatorio"], cwd=tmp_path)
    assert relatorio.returncode == 0
    assert json.loads(relatorio.stdout) == {
        "itens": [{"item": "sal", "quantidade": 1.0, "unidade": "g"}]
    }


def test_arredondamento_da_saida_preserva_fracao_no_estoque(tmp_path):
    db = tmp_path / "est.json"
    args = ["--db", str(db), "--formato", "json"]
    for quantidade in ["0.00004", "0.00004"]:
        r = rodar_cli([*args, "entrada", "--item", "sal", "--quantidade", quantidade, "--unidade", "g"])
        assert r.returncode == 0
    assert json.loads(r.stdout)["quantidade"] == 0.0001

    retirada = rodar_cli([*args, "saida", "--item", "sal", "--quantidade", "0.00008", "--unidade", "g"])
    assert retirada.returncode == 0
    assert json.loads(retirada.stdout)["quantidade"] == 0.0
