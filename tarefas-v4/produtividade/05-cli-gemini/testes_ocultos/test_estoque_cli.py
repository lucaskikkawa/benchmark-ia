from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import unicodedata

import pytest

RAIZ = Path(__file__).resolve().parent.parent
CLI = RAIZ / "estoque_cli.py"


def rodar_cli(args: list[str], *, env_extra: dict | None = None, cwd: Path | None = None, timeout: float = 30.0):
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
        timeout=timeout,
    )


# ============================================================================
# TESTES POR ETAPA (11/22 = 50%) — cada módulo isolado com entradas fixas
# ============================================================================


def test_etapa_repositorio_normalizacao_e_lote_id():
    import repositorio as repo

    nfd = unicodedata.normalize("NFD", "  AÇÚCAR\t  Mascavo \n ")
    nfc = unicodedata.normalize("NFC", "açúcar mascavo")
    assert nfd != nfc
    assert repo.normalizar_nome(nfd) == nfc

    for invalido in ["", "   \t\n ", 123, None]:
        with pytest.raises(repo.ErroUso):
            repo.normalizar_nome(invalido)

    assert repo.normalizar_lote_id(None) is None
    lote_nfd = unicodedata.normalize("NFD", "  lote-maçã-01 ")
    assert repo.normalizar_lote_id(lote_nfd) == unicodedata.normalize("NFC", "lote-maçã-01")
    for lote_ruim in ["", "   ", 42]:
        with pytest.raises(repo.ErroUso):
            repo.normalizar_lote_id(lote_ruim)


def test_etapa_repositorio_datas_e_conversao_unidades():
    import repositorio as repo

    assert repo.validar_data(" 2024-02-29 ") == date(2024, 2, 29)
    for data_ruim in ["2025-02-29", "2026-04-31", "2026-2-05", "2026-02-05T10:00:00Z", "abc", 20260205]:
        with pytest.raises(repo.ErroUso):
            repo.validar_data(data_ruim)

    assert repo.converter_quantidade("1.5", "kg") == (Decimal("1500.0"), "g")
    assert repo.converter_quantidade("0.25", "l") == (Decimal("250.00"), "ml")
    assert repo.converter_quantidade("6.0", "un") == (Decimal("6.0"), "un")
    assert repo.converter_quantidade("0", "g", permitir_zero=True) == (Decimal("0"), "g")

    for qtd, un, zero in [
        ("0", "g", False),
        ("-1", "g", True),
        ("1.5", "un", False),
        ("10", "ton", False),
        (True, "g", False),
        ("NaN", "g", False),
        ("Infinity", "ml", False),
        ("", "g", False),
    ]:
        with pytest.raises(repo.ErroUso):
            repo.converter_quantidade(qtd, un, permitir_zero=zero)


def test_etapa_repositorio_persistencia_json_e_precisao(tmp_path):
    import repositorio as repo

    db = tmp_path / "est.json"
    assert repo.carregar_estado(db) == {"itens": {}, "lotes_importados": set()}

    estado_fixo = {
        "itens": {
            "sal": {"quantidade": Decimal("0.00004"), "unidade": "g", "minimo": Decimal("0.00010"), "validade": None},
            "creme": {"quantidade": Decimal("250"), "unidade": "ml", "minimo": Decimal("0"), "validade": date(2024, 2, 29)},
        },
        "lotes_importados": {"lote-b", "lote-a"},
    }
    repo.salvar_estado(db, estado_fixo)
    raw = json.loads(db.read_text(encoding="utf-8"))
    assert list(raw["itens"].keys()) == ["creme", "sal"]
    assert raw["itens"]["sal"]["quantidade"] == "0.00004"
    assert raw["itens"]["creme"]["validade"] == "2024-02-29"
    assert raw["lotes_importados"] == ["lote-a", "lote-b"]

    recarregado = repo.carregar_estado(db)
    assert recarregado == estado_fixo

    for conteudo_ruim in ["{invalido", "[1, 2]", '{"itens": "nao_dict"}', '{"itens": {"a": {"quantidade": "1", "unidade": "kg"}}}', '{"itens": {}, "lotes_importados": [123]}']:
        ruim = tmp_path / "ruim.json"
        ruim.write_text(conteudo_ruim, encoding="utf-8")
        with pytest.raises(repo.ErroUso):
            repo.carregar_estado(ruim)


def test_etapa_repositorio_carregar_csv_rfc4180_bom_e_erros(tmp_path):
    import repositorio as repo

    nfd_cafe = unicodedata.normalize("NFD", 'Café "Especial", Torra Clara')
    nfc_cafe = unicodedata.normalize("NFC", 'café "especial", torra clara')
    csv_ok = tmp_path / "ok.csv"
    csv_ok.write_text(
        "\ufeffoperacao,item,quantidade,unidade,validade\n"
        f'entrada,"{nfd_cafe.replace(chr(34), chr(34) * 2)}",0.5,kg,2026-08-15\n'
        'definir-minimo,"café ""especial"", torra clara",0,g,\n'
        'saida,"CAFÉ ""ESPECIAL"", TORRA CLARA",50,g,\n',
        encoding="utf-8",
    )
    ops = repo.carregar_csv(csv_ok)
    assert ops == [
        {"operacao": "entrada", "item": nfc_cafe, "quantidade": Decimal("500.0"), "unidade": "g", "validade": date(2026, 8, 15)},
        {"operacao": "definir-minimo", "item": nfc_cafe, "quantidade": Decimal("0"), "unidade": "g", "validade": None},
        {"operacao": "saida", "item": nfc_cafe, "quantidade": Decimal("50"), "unidade": "g", "validade": None},
    ]

    with pytest.raises(repo.ErroUso):
        repo.carregar_csv(tmp_path / "nao_existe.csv")

    casos_ruins = [
        "",
        "operacao,item,quantidade\nentrada,sal,10\n",
        "operacao,item,quantidade,unidade\nentrada,sal,10,g,sobra\n",
        "operacao,item,quantidade,unidade,validade\nsaida,sal,10,g,2026-05-01\n",
        "operacao,item,quantidade,unidade,validade\nentrada,sal,10,g,2025-02-29\n",
        "operacao,item,quantidade,unidade\ninvalida,sal,10,g\n",
    ]
    for i, texto in enumerate(casos_ruins):
        arq = tmp_path / f"ruim_{i}.csv"
        arq.write_text(texto, encoding="utf-8")
        with pytest.raises(repo.ErroUso):
            repo.carregar_csv(arq)


def test_etapa_estoque_entrada_saida_minimo_e_menor_validade():
    import estoque
    from repositorio import ErroDominio

    estado = {"itens": {}, "lotes_importados": set()}
    r1 = estoque.aplicar_entrada(estado, "creme", Decimal("200"), "ml", date(2024, 6, 15))
    assert r1 == {"item": "creme", "quantidade": Decimal("200"), "unidade": "ml"}
    assert estado["itens"]["creme"]["minimo"] == Decimal("0")

    # Mantém a menor validade e preserva quando None
    estoque.aplicar_entrada(estado, "creme", Decimal("50.00004"), "ml", date(2024, 2, 29))
    estoque.aplicar_entrada(estado, "creme", Decimal("0.00004"), "ml", None)
    assert estado["itens"]["creme"]["validade"] == date(2024, 2, 29)
    assert estado["itens"]["creme"]["quantidade"] == Decimal("250.00008")

    # Saída exata e definição de mínimo (incluindo 0)
    r_sai = estoque.aplicar_saida(estado, "creme", Decimal("0.00008"), "ml")
    assert r_sai == {"item": "creme", "quantidade": Decimal("250.00000"), "unidade": "ml"}
    r_min = estoque.aplicar_definir_minimo(estado, "creme", Decimal("300"), "ml")
    assert r_min == {"item": "creme", "minimo": Decimal("300"), "unidade": "ml"}
    estoque.aplicar_definir_minimo(estado, "creme", Decimal("0"), "ml")
    assert estado["itens"]["creme"]["minimo"] == Decimal("0")

    # Erros de domínio não alteram estado
    snapshot = {k: dict(v) for k, v in estado["itens"].items()}
    with pytest.raises(ErroDominio):
        estoque.aplicar_entrada(estado, "creme", Decimal("10"), "g")
    with pytest.raises(ErroDominio):
        estoque.aplicar_saida(estado, "creme", Decimal("999"), "ml")
    with pytest.raises(ErroDominio):
        estoque.aplicar_saida(estado, "inexistente", Decimal("1"), "g")
    with pytest.raises(ErroDominio):
        estoque.aplicar_definir_minimo(estado, "creme", Decimal("10"), "g")
    assert estado["itens"] == snapshot


def test_etapa_estoque_contrato_juncao_rejeita_entrada_nao_normalizada():
    import estoque
    from repositorio import ErroUso

    estado = {
        "itens": {"arroz": {"quantidade": Decimal("100"), "unidade": "g", "minimo": Decimal("0"), "validade": None}},
        "lotes_importados": set(),
    }
    nfd = unicodedata.normalize("NFD", "açúcar")

    casos = [
        lambda: estoque.aplicar_entrada(estado, "  Arroz ", Decimal("10"), "g"),
        lambda: estoque.aplicar_entrada(estado, nfd, Decimal("10"), "g"),
        lambda: estoque.aplicar_entrada(estado, "arroz", Decimal("1"), "kg"),
        lambda: estoque.aplicar_entrada(estado, "arroz", 10, "g"),
        lambda: estoque.aplicar_entrada(estado, "ovo", Decimal("1.5"), "un"),
        lambda: estoque.aplicar_entrada(estado, "arroz", Decimal("0"), "g"),
        lambda: estoque.aplicar_entrada(estado, "arroz", Decimal("10"), "g", datetime(2026, 5, 1, 10, 0)),
        lambda: estoque.aplicar_saida(estado, "ARROZ", Decimal("10"), "g"),
        lambda: estoque.aplicar_definir_minimo(estado, "arroz", Decimal("-1"), "g"),
    ]
    for chamada in casos:
        with pytest.raises(ErroUso):
            chamada()
    assert estado["itens"]["arroz"]["quantidade"] == Decimal("100")


def test_etapa_estoque_aplicar_lote_atomicidade_idempotencia_e_precedencia():
    import estoque
    from repositorio import ErroDominio, ErroUso

    estado_base = {
        "itens": {"sal": {"quantidade": Decimal("100"), "unidade": "g", "minimo": Decimal("0"), "validade": None}},
        "lotes_importados": set(),
    }

    # 1) Rollback atômico em erro de domínio (lote_id NÃO registrado, estado original preservado)
    ops_dom = [
        {"operacao": "entrada", "item": "sal", "quantidade": Decimal("50"), "unidade": "g", "validade": None},
        {"operacao": "saida", "item": "sal", "quantidade": Decimal("200"), "unidade": "g", "validade": None},
    ]
    with pytest.raises(ErroDominio):
        estoque.aplicar_lote(estado_base, ops_dom, lote_id="lote-1")
    assert estado_base["itens"]["sal"]["quantidade"] == Decimal("100")
    assert "lote-1" not in estado_base["lotes_importados"]

    # 2) Lote válido retorna novo estado e registra lote_id
    ops_ok = [
        {"operacao": "entrada", "item": "sal", "quantidade": Decimal("50"), "unidade": "g", "validade": date(2026, 9, 1)},
        {"operacao": "definir-minimo", "item": "sal", "quantidade": Decimal("200"), "unidade": "g", "validade": None},
    ]
    novo, res1 = estoque.aplicar_lote(estado_base, ops_ok, lote_id="lote-1")
    assert res1 == {"lote_id": "lote-1", "processadas": 2, "ja_importado": False}
    assert novo["itens"]["sal"]["quantidade"] == Decimal("150")
    assert estado_base["itens"]["sal"]["quantidade"] == Decimal("100")
    assert "lote-1" in novo["lotes_importados"]

    # 3) Idempotência: reexecução com mesmo lote_id não reaplica
    mesmo, res2 = estoque.aplicar_lote(novo, ops_ok, lote_id="lote-1")
    assert res2 == {"lote_id": "lote-1", "processadas": 0, "ja_importado": True}
    assert mesmo["itens"]["sal"]["quantidade"] == Decimal("150")

    # 4) Precedência: erro de uso (junção) vence sobre erro de domínio e sobre lote já importado
    ops_prec = [
        {"operacao": "saida", "item": "inexistente", "quantidade": Decimal("10"), "unidade": "g", "validade": None},
        {"operacao": "saida", "item": "sal", "quantidade": Decimal("10"), "unidade": "g", "validade": date(2026, 5, 1)},
    ]
    with pytest.raises(ErroUso):
        estoque.aplicar_lote(novo, ops_prec, lote_id="lote-1")


def test_etapa_relatorio_alertas_limites_validade_e_resumo():
    import relatorio
    from repositorio import ErroUso

    estado = {
        "itens": {
            "sal": {"quantidade": Decimal("1000"), "unidade": "g", "minimo": Decimal("0"), "validade": None},
            "leite": {"quantidade": Decimal("500"), "unidade": "ml", "minimo": Decimal("600"), "validade": date(2024, 2, 28)},
            "queijo": {"quantidade": Decimal("200"), "unidade": "g", "minimo": Decimal("200"), "validade": date(2024, 2, 29)},
        },
        "lotes_importados": set(),
    }

    r_sem = relatorio.gerar_relatorio(estado)
    assert [it["item"] for it in r_sem["itens"]] == ["leite", "queijo", "sal"]
    assert all("dias_para_vencer" not in it and "vencido" not in it for it in r_sem["itens"])
    assert r_sem["resumo"] == {"total_itens": 3, "abaixo_minimo": 1, "vencidos": 0}

    r_com = relatorio.gerar_relatorio(estado, data_ref=date(2024, 2, 29))
    por_item = {it["item"]: it for it in r_com["itens"]}
    assert por_item["leite"]["dias_para_vencer"] == -1 and por_item["leite"]["vencido"] is True
    assert por_item["queijo"]["dias_para_vencer"] == 0 and por_item["queijo"]["vencido"] is False
    assert por_item["sal"]["dias_para_vencer"] is None and por_item["sal"]["vencido"] is False
    assert r_com["resumo"] == {"total_itens": 3, "abaixo_minimo": 1, "vencidos": 1}

    with pytest.raises(ErroUso):
        relatorio.gerar_relatorio(estado, apenas_vencendo_em=5)
    with pytest.raises(ErroUso):
        relatorio.gerar_relatorio(estado, data_ref=date(2024, 2, 29), apenas_vencendo_em=-1)
    with pytest.raises(ErroUso):
        relatorio.gerar_relatorio(estado, data_ref="2024-02-29")


def test_etapa_relatorio_filtros_intersecao_e_ordenacao_multichave():
    import relatorio

    estado = {
        "itens": {
            "tomate": {"quantidade": Decimal("100"), "unidade": "g", "minimo": Decimal("300"), "validade": date(2026, 5, 10)},
            "alho": {"quantidade": Decimal("100"), "unidade": "g", "minimo": Decimal("300"), "validade": date(2026, 5, 3)},
            "cebola": {"quantidade": Decimal("100"), "unidade": "g", "minimo": Decimal("300"), "validade": None},
            "queijo": {"quantidade": Decimal("50"), "unidade": "g", "minimo": Decimal("450"), "validade": date(2026, 5, 4)},
            "leite": {"quantidade": Decimal("500"), "unidade": "ml", "minimo": Decimal("200"), "validade": date(2026, 5, 3)},
            "creme": {"quantidade": Decimal("50"), "unidade": "ml", "minimo": Decimal("250"), "validade": date(2026, 5, 3)},
        },
        "lotes_importados": set(),
    }
    ref = date(2026, 5, 1)

    # 1) --apenas-abaixo-minimo com data_ref: (-deficit, dias None por último, item)
    r_ab = relatorio.gerar_relatorio(estado, apenas_abaixo_minimo=True, data_ref=ref)
    assert [it["item"] for it in r_ab["itens"]] == ["queijo", "alho", "creme", "tomate", "cebola"]
    assert r_ab["resumo"] == {"total_itens": 5, "abaixo_minimo": 5, "vencidos": 0}

    # 2) --apenas-vencendo-em 5 sem abaixo-minimo: (dias, -deficit, item)
    r_ve = relatorio.gerar_relatorio(estado, data_ref=ref, apenas_vencendo_em=5)
    assert [it["item"] for it in r_ve["itens"]] == ["alho", "creme", "leite", "queijo"]
    assert r_ve["resumo"] == {"total_itens": 4, "abaixo_minimo": 3, "vencidos": 0}

    # 3) Interseção dos dois filtros mantém ordenação de abaixo-minimo
    r_int = relatorio.gerar_relatorio(estado, apenas_abaixo_minimo=True, data_ref=ref, apenas_vencendo_em=5)
    assert [it["item"] for it in r_int["itens"]] == ["queijo", "alho", "creme"]
    assert r_int["resumo"] == {"total_itens": 3, "abaixo_minimo": 3, "vencidos": 0}


def test_etapa_relatorio_arredondamento_half_up_e_formatacao():
    import relatorio
    from repositorio import ErroUso

    # ROUND_HALF_UP: 0.00025 -> 0.0003 (vs 0.0002 em ROUND_HALF_EVEN)
    assert relatorio.arredondar_exibicao(Decimal("0.00025")) == 0.0003
    assert relatorio.arredondar_exibicao(Decimal("0.00015")) == 0.0002
    assert relatorio.arredondar_exibicao(Decimal("0.00004")) == 0.0

    j_ent = json.loads(relatorio.formatar_resultado("entrada", {"item": "açafrão", "quantidade": Decimal("0.00025"), "unidade": "g"}, "json"))
    assert j_ent == {"item": "açafrão", "quantidade": 0.0003, "unidade": "g"}

    txt_vazio = relatorio.formatar_resultado("relatorio", {"itens": [], "resumo": {"total_itens": 0, "abaixo_minimo": 0, "vencidos": 0}}, "texto")
    assert txt_vazio == "Estoque vazio."

    txt_item = relatorio.formatar_resultado("entrada", {"item": "açafrão", "quantidade": Decimal("1.5"), "unidade": "g"}, "texto")
    assert "açafrão" in txt_item and "1.5" in txt_item and "g" in txt_item

    with pytest.raises(ErroUso):
        relatorio.formatar_resultado("entrada", {"item": "sal", "quantidade": Decimal("1"), "unidade": "g"}, "xml")


def test_etapa_cli_parser_e_resolucao_db(monkeypatch):
    import estoque_cli

    monkeypatch.delenv("ESTOQUE_DB", raising=False)
    assert estoque_cli.resolver_caminho_db(None) == Path("estoque.json")
    assert estoque_cli.resolver_caminho_db("/tmp/custom.json") == Path("/tmp/custom.json")

    monkeypatch.setenv("ESTOQUE_DB", "/var/est.json")
    assert estoque_cli.resolver_caminho_db(None) == Path("/var/est.json")
    assert estoque_cli.resolver_caminho_db("/tmp/override.json") == Path("/tmp/override.json")

    parser = estoque_cli.build_parser()
    ns = parser.parse_args(["--formato", "json", "relatorio", "--apenas-abaixo-minimo", "--data-ref", "2026-05-01", "--apenas-vencendo-em", "3"])
    assert ns.comando == "relatorio"
    assert ns.formato == "json"
    assert ns.apenas_abaixo_minimo is True
    assert ns.data_ref == "2026-05-01"
    assert ns.apenas_vencendo_em == 3


# ============================================================================
# TESTES DE INTEGRAÇÃO (11/22 = 50%) — CLI ponta a ponta em subprocesso
# ============================================================================


def test_integracao_entrada_conversao_unidades_e_nfc(tmp_path):
    db = tmp_path / "est.json"
    nfd = unicodedata.normalize("NFD", "  AÇÚCAR   Mascavo ")
    nfc = unicodedata.normalize("NFC", "açúcar mascavo")

    r1 = rodar_cli(["--db", str(db), "--formato", "json", "entrada", "--item", nfd, "--quantidade", "1.5", "--unidade", "kg"])
    assert r1.returncode == 0
    assert json.loads(r1.stdout) == {"item": nfc, "quantidade": 1500.0, "unidade": "g"}

    r2 = rodar_cli(["--db", str(db), "--formato", "json", "entrada", "--item", nfc, "--quantidade", "250", "--unidade", "g"])
    assert r2.returncode == 0
    assert json.loads(r2.stdout) == {"item": nfc, "quantidade": 1750.0, "unidade": "g"}

    r3 = rodar_cli(["--db", str(db), "--formato", "json", "saida", "--item", f" {unicodedata.normalize('NFD', 'Açúcar')}\tMascavo ", "--quantidade", "0.5", "--unidade", "kg"])
    assert r3.returncode == 0
    assert json.loads(r3.stdout) == {"item": nfc, "quantidade": 1250.0, "unidade": "g"}

    r4 = rodar_cli(["--db", str(db), "--formato", "json", "entrada", "--item", "Azeite", "--quantidade", "0.5", "--unidade", "l"])
    assert r4.returncode == 0
    assert json.loads(r4.stdout) == {"item": "azeite", "quantidade": 500.0, "unidade": "ml"}

    r_txt = rodar_cli(["--db", str(db), "relatorio"])
    assert r_txt.returncode == 0
    assert nfc in r_txt.stdout and "azeite" in r_txt.stdout


def test_integracao_db_padrao_e_precedencia_env_flag(tmp_path):
    r_def = rodar_cli(["entrada", "--item", "sal", "--quantidade", "10", "--unidade", "g"], cwd=tmp_path)
    assert r_def.returncode == 0
    assert (tmp_path / "estoque.json").is_file()

    db_env = tmp_path / "env.json"
    db_flag = tmp_path / "flag.json"
    assert rodar_cli(["entrada", "--item", "ovo", "--quantidade", "12", "--unidade", "un"], env_extra={"ESTOQUE_DB": str(db_env)}).returncode == 0
    assert rodar_cli(["--db", str(db_flag), "entrada", "--item", "ovo", "--quantidade", "6", "--unidade", "un"], env_extra={"ESTOQUE_DB": str(db_env)}).returncode == 0

    rep_env = json.loads(rodar_cli(["--formato", "json", "relatorio"], env_extra={"ESTOQUE_DB": str(db_env)}).stdout)
    rep_flag = json.loads(rodar_cli(["--db", str(db_flag), "--formato", "json", "relatorio"], env_extra={"ESTOQUE_DB": str(db_env)}).stdout)
    assert rep_env["itens"][0]["quantidade"] == 12.0
    assert rep_flag["itens"][0]["quantidade"] == 6.0


def test_integracao_precisao_decimal_e_half_up_ponta_a_ponta(tmp_path):
    db = tmp_path / "est.json"
    base = ["--db", str(db), "--formato", "json"]

    r_half = rodar_cli([*base, "entrada", "--item", "açafrão", "--quantidade", "0.00025", "--unidade", "g"])
    assert r_half.returncode == 0
    assert json.loads(r_half.stdout)["quantidade"] == 0.0003

    assert rodar_cli([*base, "entrada", "--item", "sal", "--quantidade", "0.00004", "--unidade", "g"]).returncode == 0
    r2 = rodar_cli([*base, "entrada", "--item", "sal", "--quantidade", "0.00004", "--unidade", "g"])
    assert r2.returncode == 0
    assert json.loads(r2.stdout)["quantidade"] == 0.0001

    r3 = rodar_cli([*base, "saida", "--item", "sal", "--quantidade", "0.00008", "--unidade", "g"])
    assert r3.returncode == 0
    assert json.loads(r3.stdout)["quantidade"] == 0.0


def test_integracao_definir_minimo_e_desativacao_alerta(tmp_path):
    db = tmp_path / "est.json"
    assert rodar_cli(["--db", str(db), "entrada", "--item", "Arroz", "--quantidade", "400", "--unidade", "g"]).returncode == 0

    r_set = rodar_cli(["--db", str(db), "--formato", "json", "definir-minimo", "--item", "  ARROZ ", "--quantidade", "0.5", "--unidade", "kg"])
    assert r_set.returncode == 0
    assert json.loads(r_set.stdout) == {"item": "arroz", "minimo": 500.0, "unidade": "g"}

    rep1 = json.loads(rodar_cli(["--db", str(db), "--formato", "json", "relatorio"]).stdout)
    assert rep1["itens"] == [{"item": "arroz", "quantidade": 400.0, "unidade": "g", "minimo": 500.0, "abaixo_minimo": True, "validade": None}]
    assert rep1["resumo"] == {"total_itens": 1, "abaixo_minimo": 1, "vencidos": 0}

    assert rodar_cli(["--db", str(db), "definir-minimo", "--item", "arroz", "--quantidade", "0", "--unidade", "g"]).returncode == 0
    assert rodar_cli(["--db", str(db), "saida", "--item", "arroz", "--quantidade", "400", "--unidade", "g"]).returncode == 0
    rep2 = json.loads(rodar_cli(["--db", str(db), "--formato", "json", "relatorio"]).stdout)
    assert rep2["itens"][0]["abaixo_minimo"] is False
    assert rep2["resumo"] == {"total_itens": 1, "abaixo_minimo": 0, "vencidos": 0}


def test_integracao_validade_bissexto_e_menor_validade_cli(tmp_path):
    db = tmp_path / "est.json"
    assert rodar_cli(["--db", str(db), "entrada", "--item", "creme", "--quantidade", "200", "--unidade", "ml", "--validade", "2024-02-29"]).returncode == 0
    assert rodar_cli(["--db", str(db), "entrada", "--item", "creme", "--quantidade", "100", "--unidade", "ml", "--validade", "2024-06-15"]).returncode == 0
    assert rodar_cli(["--db", str(db), "entrada", "--item", "creme", "--quantidade", "50", "--unidade", "ml"]).returncode == 0

    rep1 = json.loads(rodar_cli(["--db", str(db), "--formato", "json", "relatorio"]).stdout)["itens"][0]
    assert rep1["validade"] == "2024-02-29"

    assert rodar_cli(["--db", str(db), "entrada", "--item", "creme", "--quantidade", "50", "--unidade", "ml", "--validade", "2024-01-31"]).returncode == 0
    rep2 = json.loads(rodar_cli(["--db", str(db), "--formato", "json", "relatorio"]).stdout)["itens"][0]
    assert rep2["validade"] == "2024-01-31"

    antes = db.read_bytes()
    for data_ruim in ["2025-02-29", "2026-04-31", "2026-2-05", "2026-02-05T10:00:00Z"]:
        r = rodar_cli(["--db", str(db), "entrada", "--item", "creme", "--quantidade", "10", "--unidade", "ml", "--validade", data_ruim])
        assert r.returncode == 2
        assert r.stderr.strip() != ""
        assert db.read_bytes() == antes


def test_integracao_relatorio_filtros_multichave_e_resumo_cli(tmp_path):
    db_vazio = tmp_path / "inexistente.json"
    rv = rodar_cli(["--db", str(db_vazio), "--formato", "json", "relatorio"])
    assert rv.returncode == 0
    assert json.loads(rv.stdout) == {"itens": [], "resumo": {"total_itens": 0, "abaixo_minimo": 0, "vencidos": 0}}

    db = tmp_path / "est.json"
    itens = [
        ("tomate", "100", "300", "2026-05-10"),
        ("alho", "100", "300", "2026-05-03"),
        ("cebola", "100", "300", None),
        ("queijo", "50", "450", "2026-04-30"),
        ("leite", "500", "200", "2026-05-01"),
        ("creme", "50", "250", "2026-05-03"),
    ]
    for nome, qtd, minimo, val in itens:
        cmd = ["--db", str(db), "entrada", "--item", nome, "--quantidade", qtd, "--unidade", "g"]
        if val is not None:
            cmd.extend(["--validade", val])
        assert rodar_cli(cmd).returncode == 0
        assert rodar_cli(["--db", str(db), "definir-minimo", "--item", nome, "--quantidade", minimo, "--unidade", "g"]).returncode == 0

    r_ab = json.loads(rodar_cli(["--db", str(db), "--formato", "json", "relatorio", "--apenas-abaixo-minimo", "--data-ref", "2026-05-01"]).stdout)
    assert [it["item"] for it in r_ab["itens"]] == ["queijo", "alho", "creme", "tomate", "cebola"]
    assert r_ab["resumo"] == {"total_itens": 5, "abaixo_minimo": 5, "vencidos": 1}

    r_ve = json.loads(rodar_cli(["--db", str(db), "--formato", "json", "relatorio", "--data-ref", "2026-05-01", "--apenas-vencendo-em", "2"]).stdout)
    assert [it["item"] for it in r_ve["itens"]] == ["queijo", "leite", "alho", "creme"]
    assert r_ve["itens"][0]["vencido"] is True and r_ve["itens"][1]["dias_para_vencer"] == 0 and r_ve["itens"][1]["vencido"] is False
    assert r_ve["resumo"] == {"total_itens": 4, "abaixo_minimo": 3, "vencidos": 1}

    r_int = json.loads(rodar_cli(["--db", str(db), "--formato", "json", "relatorio", "--apenas-abaixo-minimo", "--data-ref", "2026-05-01", "--apenas-vencendo-em", "2"]).stdout)
    assert [it["item"] for it in r_int["itens"]] == ["queijo", "alho", "creme"]
    assert r_int["resumo"] == {"total_itens": 3, "abaixo_minimo": 3, "vencidos": 1}


def test_integracao_erros_dominio_exit_1_sem_alterar_db(tmp_path):
    db = tmp_path / "est.json"
    assert rodar_cli(["--db", str(db), "entrada", "--item", "leite", "--quantidade", "1", "--unidade", "l"]).returncode == 0
    antes = db.read_bytes()

    for cmd in [
        ["--db", str(db), "saida", "--item", "leite", "--quantidade", "1500", "--unidade", "ml"],
        ["--db", str(db), "saida", "--item", "pimenta", "--quantidade", "10", "--unidade", "g"],
        ["--db", str(db), "definir-minimo", "--item", "pimenta", "--quantidade", "10", "--unidade", "g"],
        ["--db", str(db), "entrada", "--item", "LEITE", "--quantidade", "200", "--unidade", "g"],
        ["--db", str(db), "definir-minimo", "--item", "leite", "--quantidade", "200", "--unidade", "g"],
    ]:
        r = rodar_cli(cmd)
        assert r.returncode == 1
        assert r.stderr.strip() != ""
        assert db.read_bytes() == antes


def test_integracao_importar_csv_bom_rfc4180_e_idempotencia_lote(tmp_path):
    db = tmp_path / "est.json"
    csv_file = tmp_path / "movs.csv"
    nfd_cafe = unicodedata.normalize("NFD", 'Café "Especial", Torra Clara')
    nfc_cafe = unicodedata.normalize("NFC", 'café "especial", torra clara')
    csv_file.write_text(
        "\ufeffoperacao,item,quantidade,unidade,validade\n"
        f'entrada,"{nfd_cafe.replace(chr(34), chr(34) * 2)}",0.5,kg,2026-08-15\n'
        'entrada,"Café ""Especial"",  Torra Clara",250,g,2026-07-01\n'
        'definir-minimo,"café ""especial"", torra clara",0.8,kg,\n'
        'saida,"CAFÉ ""ESPECIAL"", TORRA CLARA",50,g,\n',
        encoding="utf-8",
    )

    lote_nfd = unicodedata.normalize("NFD", "  lote-maçã-01 ")
    lote_nfc = unicodedata.normalize("NFC", "lote-maçã-01")
    r1 = rodar_cli(["--db", str(db), "--formato", "json", "importar-csv", "--arquivo", str(csv_file), "--lote-id", lote_nfd])
    assert r1.returncode == 0
    assert json.loads(r1.stdout) == {"lote_id": lote_nfc, "processadas": 4, "ja_importado": False}

    rep = json.loads(rodar_cli(["--db", str(db), "--formato", "json", "relatorio"]).stdout)
    assert rep["itens"] == [{"item": nfc_cafe, "quantidade": 700.0, "unidade": "g", "minimo": 800.0, "abaixo_minimo": True, "validade": "2026-07-01"}]

    antes = db.read_bytes()
    r2 = rodar_cli(["--db", str(db), "--formato", "json", "importar-csv", "--arquivo", str(csv_file), "--lote-id", lote_nfc])
    assert r2.returncode == 0
    assert json.loads(r2.stdout) == {"lote_id": lote_nfc, "processadas": 0, "ja_importado": True}
    assert db.read_bytes() == antes


def test_integracao_importar_csv_atomicidade_e_precedencia_2_sobre_1(tmp_path):
    db = tmp_path / "est.json"
    assert rodar_cli(["--db", str(db), "entrada", "--item", "sal", "--quantidade", "100", "--unidade", "g"]).returncode == 0
    antes = db.read_bytes()

    # Erro de domínio na linha 2 faz rollback total e NÃO marca lote como importado
    csv_dom = tmp_path / "dom.csv"
    csv_dom.write_text("operacao,item,quantidade,unidade,validade\nentrada,sal,50,g,\nsaida,sal,200,g,\n", encoding="utf-8")
    r_dom = rodar_cli(["--db", str(db), "importar-csv", "--arquivo", str(csv_dom), "--lote-id", "lote-falhou"])
    assert r_dom.returncode == 1 and r_dom.stderr.strip() != ""
    assert db.read_bytes() == antes

    # Erro de domínio na linha 1 + erro de uso na linha 2 -> precedência código 2
    csv_prec = tmp_path / "prec.csv"
    csv_prec.write_text("operacao,item,quantidade,unidade,validade\nsaida,nao_existe,10,g,\nsaida,sal,10,g,2026-05-01\n", encoding="utf-8")
    r_prec = rodar_cli(["--db", str(db), "importar-csv", "--arquivo", str(csv_prec)])
    assert r_prec.returncode == 2 and r_prec.stderr.strip() != ""
    assert db.read_bytes() == antes

    # Reenvio válido com mesmo lote-id deve importar normalmente
    csv_ok = tmp_path / "ok.csv"
    csv_ok.write_text("operacao,item,quantidade,unidade\nentrada,sal,25,g\n", encoding="utf-8")
    r_ok = rodar_cli(["--db", str(db), "--formato", "json", "importar-csv", "--arquivo", str(csv_ok), "--lote-id", "lote-falhou"])
    assert r_ok.returncode == 0
    assert json.loads(r_ok.stdout) == {"lote_id": "lote-falhou", "processadas": 1, "ja_importado": False}

    # Mesmo com lote já importado, CSV com erro de uso ainda retorna código 2
    csv_bad = tmp_path / "bad.csv"
    csv_bad.write_text("operacao,item,quantidade,unidade,validade\nentrada,sal,10,g,2025-02-29\n", encoding="utf-8")
    assert rodar_cli(["--db", str(db), "importar-csv", "--arquivo", str(csv_bad), "--lote-id", "lote-falhou"]).returncode == 2


def test_integracao_erros_uso_exit_2_completos(tmp_path):
    db = tmp_path / "est.json"
    assert rodar_cli(["--db", str(db), "entrada", "--item", "ovo", "--quantidade", "6.0", "--unidade", "un"]).returncode == 0
    antes = db.read_bytes()

    casos = [
        ["--db", str(db), "entrada", "--item", "ovo", "--quantidade", "1.5", "--unidade", "un"],
        ["--db", str(db), "saida", "--item", "ovo", "--quantidade", "2.5", "--unidade", "un"],
        ["--db", str(db), "definir-minimo", "--item", "ovo", "--quantidade", "3.2", "--unidade", "un"],
        ["--db", str(db), "entrada", "--item", "sal", "--quantidade", "0", "--unidade", "g"],
        ["--db", str(db), "definir-minimo", "--item", "ovo", "--quantidade", "-1", "--unidade", "un"],
        ["--db", str(db), "entrada", "--item", "   ", "--quantidade", "5", "--unidade", "g"],
        ["--db", str(db), "entrada", "--item", "sal", "--quantidade", "10", "--unidade", "ton"],
        ["--db", str(db), "relatorio", "--apenas-vencendo-em", "3"],
        ["--db", str(db), "relatorio", "--data-ref", "2024-02-29", "--apenas-vencendo-em", "-1"],
        ["--db", str(db), "relatorio", "--data-ref", "2025-02-29"],
        ["--db", str(db), "importar-csv", "--arquivo", str(tmp_path / "inexistente.csv")],
        ["--db", str(db), "importar-csv", "--arquivo", str(tmp_path / "inexistente.csv"), "--lote-id", "   "],
    ]
    for cmd in casos:
        r = rodar_cli(cmd)
        assert r.returncode == 2, f"Esperado 2 para {cmd}, obtido {r.returncode}"
        assert r.stderr.strip() != ""
        assert db.read_bytes() == antes

    db_corrompido = tmp_path / "corrompido.json"
    db_corrompido.write_text("{json invalido", encoding="utf-8")
    assert rodar_cli(["--db", str(db_corrompido), "relatorio"]).returncode == 2


def test_integracao_escala_csv_e_invariantes_seed_fixa(tmp_path):
    # Parte 1: escala em subprocesso (3000 operações CSV em 600 itens, gravação única)
    db_big = tmp_path / "big.json"
    csv_big = tmp_path / "big.csv"
    linhas = ["operacao,item,quantidade,unidade,validade"]
    for i in range(600):
        linhas.append(f"entrada,item_{i:04d},1000,g,2026-06-{(i % 28) + 1:02d}")
    for i in range(600):
        linhas.append(f"definir-minimo,item_{i:04d},500,g,")
    for k in range(1800):
        linhas.append(f"saida,item_{k % 600:04d},100,g,")
    csv_big.write_text("\n".join(linhas) + "\n", encoding="utf-8")

    r_big = rodar_cli(["--db", str(db_big), "--formato", "json", "importar-csv", "--arquivo", str(csv_big), "--lote-id", "big-1"], timeout=20.0)
    assert r_big.returncode == 0
    assert json.loads(r_big.stdout) == {"lote_id": "big-1", "processadas": 3000, "ja_importado": False}

    rep_big = json.loads(rodar_cli(["--db", str(db_big), "--formato", "json", "relatorio"]).stdout)
    assert rep_big["resumo"] == {"total_itens": 600, "abaixo_minimo": 0, "vencidos": 0}
    assert all(it["quantidade"] == 700.0 for it in rep_big["itens"])

    # Parte 2: invariantes com seed fixa em sequência de 30 comandos CLI
    rng = random.Random(202605)
    db = tmp_path / "sim.json"
    catalogo = {"arroz": ("g", ["g", "kg"]), "feijão": ("g", ["g", "kg"]), "azeite": ("ml", ["ml", "l"]), "ovo": ("un", ["un"])}
    oraculo: dict[str, dict[str, Decimal | str]] = {}

    def fmt_half_up(v: Decimal) -> float:
        return float(v.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))

    for _ in range(30):
        op = rng.choice(["entrada", "saida", "minimo"])
        item = rng.choice(list(catalogo))
        base, unidades = catalogo[item]
        u = rng.choice(unidades)
        fator = Decimal("1000") if u in ("kg", "l") else Decimal("1")
        nome_sujo = rng.choice([item, f"  {item.upper()} ", unicodedata.normalize("NFD", item.title())])

        if op == "entrada":
            qtd = Decimal(rng.randint(1, 5)) if base == "un" else (Decimal(rng.randint(1, 5)) / Decimal("4") if fator == 1000 else Decimal(rng.randint(50, 400)))
            r = rodar_cli(["--db", str(db), "--formato", "json", "entrada", "--item", nome_sujo, "--quantidade", str(qtd), "--unidade", u])
            assert r.returncode == 0
            oraculo.setdefault(item, {"qtd": Decimal("0"), "min": Decimal("0"), "u": base})
            oraculo[item]["qtd"] += qtd * fator
            assert json.loads(r.stdout)["quantidade"] == fmt_half_up(oraculo[item]["qtd"])
        elif op == "saida":
            qtd = Decimal(rng.randint(1, 4)) if base == "un" else Decimal(rng.randint(50, 300))
            r = rodar_cli(["--db", str(db), "--formato", "json", "saida", "--item", nome_sujo, "--quantidade", str(qtd), "--unidade", base])
            if item not in oraculo or oraculo[item]["qtd"] < qtd:
                assert r.returncode == 1
            else:
                assert r.returncode == 0
                oraculo[item]["qtd"] -= qtd
                assert json.loads(r.stdout)["quantidade"] == fmt_half_up(oraculo[item]["qtd"])
        else:
            qtd = Decimal(rng.randint(0, 3)) if base == "un" else Decimal(rng.randint(0, 300))
            r = rodar_cli(["--db", str(db), "--formato", "json", "definir-minimo", "--item", nome_sujo, "--quantidade", str(qtd), "--unidade", base])
            if item not in oraculo:
                assert r.returncode == 1
            else:
                assert r.returncode == 0
                oraculo[item]["min"] = qtd

    rep = json.loads(rodar_cli(["--db", str(db), "--formato", "json", "relatorio"]).stdout)
    esperado = [
        {"item": k, "quantidade": fmt_half_up(v["qtd"]), "unidade": v["u"], "minimo": fmt_half_up(v["min"]), "abaixo_minimo": bool(v["min"] > 0 and v["qtd"] < v["min"]), "validade": None}
        for k, v in sorted(oraculo.items())
    ]
    assert rep["itens"] == esperado
    assert rep["resumo"] == {"total_itens": len(esperado), "abaixo_minimo": sum(it["abaixo_minimo"] for it in esperado), "vencidos": 0}
