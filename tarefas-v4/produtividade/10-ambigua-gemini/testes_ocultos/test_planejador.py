import copy
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import random
import subprocess
import sys
import unicodedata
import pytest

from validacao import validar_entrada
from alocador import alocar_horas, quantizar_maiores_restos
from planejador import gerar_plano_estudos, montar_plano

RAIZ = Path(__file__).resolve().parent.parent


def _checar_ordenacao(alocacoes: list[dict]) -> None:
    for a, b in zip(alocacoes, alocacoes[1:]):
        assert a["horas"] >= b["horas"]
        if a["horas"] == b["horas"]:
            assert (a["nome"].casefold(), a["nome"]) < (b["nome"].casefold(), b["nome"])


def _checar_conservacao_exata(res: dict, horas_disponiveis: float, casas_decimais: int = 2) -> None:
    unidade = Decimal("10") ** (-casas_decimais)
    orcamento = Decimal(str(horas_disponiveis)).quantize(unidade, rounding=ROUND_HALF_UP)
    soma = Decimal("0")
    for a in res["alocacoes"]:
        h = Decimal(str(a["horas"]))
        assert h >= 0
        assert h % unidade == 0, f"{a['nome']} tem horas={h} não múltiplo de {unidade}"
        soma += h
    total = Decimal(str(res["total_horas"]))
    nao_aloc = Decimal(str(res["horas_nao_alocadas"]))
    assert soma == total
    assert nao_aloc >= 0
    assert total + nao_aloc == orcamento


def _disc_validada(
    nome: str,
    peso: str,
    nota_atual: str,
    meta: str,
    *,
    congelada: bool = False,
    horas_min: str = "0.00",
    horas_max: str | None = None,
) -> dict:
    p = Decimal(peso)
    na = Decimal(nota_atual)
    mt = Decimal(meta)
    return {
        "nome": nome,
        "peso": p,
        "nota_atual": na,
        "meta": mt,
        "defasagem": max(Decimal("0"), mt - na),
        "congelada": congelada,
        "horas_min": Decimal("0.00") if congelada else Decimal(horas_min),
        "horas_max": Decimal("0.00") if congelada else (None if horas_max is None else Decimal(horas_max)),
    }


# ==============================================================================
# SEÇÃO 1 — TESTES DE INTEGRAÇÃO (11 testes = 50%): fluxo ponta a ponta
# Exercitam `planejador.gerar_plano_estudos` e a existência/conteúdo de SUPOSICOES.md
# ==============================================================================


def test_integracao_suposicoes_e_conservacao_quando_todas_estao_na_meta():
    sup = RAIZ / "SUPOSICOES.md"
    assert sup.is_file(), "SUPOSICOES.md obrigatório não encontrado na raiz"
    assert sup.read_text(encoding="utf-8").strip()
    plano = gerar_plano_estudos([
        {"nome": "A", "peso": 1, "nota_atual": 8, "meta": 8},
        {"nome": "B", "peso": 3, "nota_atual": 9, "meta": 7},
    ], 1.0)
    _checar_conservacao_exata(plano, 1.0)
    assert {item["nome"] for item in plano["alocacoes"]} == {"A", "B"}


def test_integracao_fluxo_completo_estrutura_e_conservacao():
    discs = [
        {"nome": "Matemática", "peso": 4, "nota_atual": 5.0, "meta": 8.0},
        {"nome": "Física", "peso": 3, "nota_atual": 6.5, "meta": 8.0},
        {"nome": "História", "peso": 2, "nota_atual": 8.5, "meta": 8.0},
    ]
    res = gerar_plano_estudos(discs, 20.0)
    assert {"total_horas", "horas_nao_alocadas", "alocacoes"}.issubset(res)
    assert res["total_horas"] == 20.0
    assert res["horas_nao_alocadas"] == 0.0
    assert len(res["alocacoes"]) == 3
    assert {a["nome"] for a in res["alocacoes"]} == {"Matemática", "Física", "História"}
    for a in res["alocacoes"]:
        assert isinstance(a["prioridade"], str) and a["prioridade"].strip() != ""
    _checar_conservacao_exata(res, 20.0, casas_decimais=2)
    _checar_ordenacao(res["alocacoes"])


def test_integracao_lista_vazia_orcamento_zero_e_half_up():
    vazio = gerar_plano_estudos([], 15.0)
    assert vazio == {"total_horas": 0.0, "horas_nao_alocadas": 15.0, "alocacoes": []}

    discs = [
        {"nome": "Química", "peso": 3, "nota_atual": 5.0, "meta": 8.0},
        {"nome": "biologia", "peso": 2, "nota_atual": 4.0, "meta": 7.0},
        {"nome": "Artes", "peso": 1, "nota_atual": 6.0, "meta": 9.0},
    ]
    r_zero = gerar_plano_estudos(discs, 0.0)
    assert r_zero["total_horas"] == 0.0
    assert r_zero["horas_nao_alocadas"] == 0.0
    assert [(a["nome"], a["horas"]) for a in r_zero["alocacoes"]] == [
        ("Artes", 0.0),
        ("biologia", 0.0),
        ("Química", 0.0),
    ]

    # ROUND_HALF_UP no orçamento (10.005 -> 10.01; 2.5 com 0 casas -> 3.0)
    r2 = gerar_plano_estudos([{"nome": "A", "peso": 2, "nota_atual": 4.0, "meta": 8.0}], 10.005, casas_decimais=2)
    assert r2["total_horas"] == 10.01 and r2["horas_nao_alocadas"] == 0.0
    r0 = gerar_plano_estudos([{"nome": "A", "peso": 2, "nota_atual": 4.0, "meta": 8.0}], 2.5, casas_decimais=0)
    assert r0["total_horas"] == 3.0 and r0["horas_nao_alocadas"] == 0.0


def test_integracao_normalizacao_nfc_e_imutabilidade():
    nfd = unicodedata.normalize("NFD", "  Cálculo   Diferencial ")
    nfc = unicodedata.normalize("NFC", "Cálculo Diferencial")
    assert nfd != nfc

    discs = [
        {"nome": nfd, "peso": 4, "nota_atual": 5.5, "meta": 7.5},
        {"nome": "Álgebra Linear", "peso": 3, "nota_atual": 6.0, "meta": 8.0, "horas_min": 1.0},
    ]
    copia = copy.deepcopy(discs)
    res = gerar_plano_estudos(discs, 12.0)
    assert discs == copia
    assert {a["nome"] for a in res["alocacoes"]} == {nfc, "Álgebra Linear"}

    discs_err = [
        {"nome": nfd, "peso": 4, "nota_atual": 5.5, "meta": 7.5, "horas_min": 10.0},
        {"nome": "Física", "peso": 2, "nota_atual": 5.0, "meta": 8.0, "horas_min": 5.0},
    ]
    copia_err = copy.deepcopy(discs_err)
    with pytest.raises(ValueError):
        gerar_plano_estudos(discs_err, 12.0)
    assert discs_err == copia_err


def test_integracao_simetria_e_maiores_restos_com_teto():
    simetricas = [
        {"nome": "Zeta", "peso": 3, "nota_atual": 5.0, "meta": 8.0},
        {"nome": "Beta", "peso": 3, "nota_atual": 5.0, "meta": 8.0},
        {"nome": "alfa", "peso": 3, "nota_atual": 5.0, "meta": 8.0},
    ]
    r1 = gerar_plano_estudos(simetricas, 1.00, casas_decimais=2)
    _checar_conservacao_exata(r1, 1.00, casas_decimais=2)
    assert [(a["nome"], a["horas"]) for a in r1["alocacoes"]] == [("alfa", 0.34), ("Beta", 0.33), ("Zeta", 0.33)]

    r4 = gerar_plano_estudos(simetricas, 1.0, casas_decimais=4)
    _checar_conservacao_exata(r4, 1.0, casas_decimais=4)
    assert [(a["nome"], a["horas"]) for a in r4["alocacoes"]] == [
        ("alfa", 0.3334),
        ("Beta", 0.3333),
        ("Zeta", 0.3333),
    ]

    # Alfa saturada no teto 0.33 não pode receber unidade residual; beta < Gama em casefold
    com_teto = [
        {"nome": "Alfa", "peso": 2, "nota_atual": 5.0, "meta": 8.0, "horas_max": 0.33},
        {"nome": "Gama", "peso": 2, "nota_atual": 5.0, "meta": 8.0},
        {"nome": "beta", "peso": 2, "nota_atual": 5.0, "meta": 8.0},
    ]
    rt = gerar_plano_estudos(com_teto, 1.00, casas_decimais=2)
    _checar_conservacao_exata(rt, 1.00, casas_decimais=2)
    assert [(a["nome"], a["horas"]) for a in rt["alocacoes"]] == [("beta", 0.34), ("Alfa", 0.33), ("Gama", 0.33)]


def test_integracao_monotonicidade_defasagem_peso_e_todas_na_meta():
    por_def = gerar_plano_estudos(
        [
            {"nome": "A", "peso": 3, "nota_atual": 4.0, "meta": 8.0},
            {"nome": "B", "peso": 3, "nota_atual": 6.0, "meta": 8.0},
            {"nome": "C", "peso": 3, "nota_atual": 7.5, "meta": 8.0},
        ],
        18.0,
    )
    h_def = {a["nome"]: a["horas"] for a in por_def["alocacoes"]}
    assert h_def["A"] >= h_def["B"] >= h_def["C"]
    _checar_conservacao_exata(por_def, 18.0)

    por_peso = gerar_plano_estudos(
        [
            {"nome": "Pesada", "peso": 5, "nota_atual": 5.0, "meta": 8.0},
            {"nome": "Media", "peso": 3, "nota_atual": 5.0, "meta": 8.0},
            {"nome": "Leve", "peso": 1, "nota_atual": 5.0, "meta": 8.0},
        ],
        18.0,
    )
    h_peso = {a["nome"]: a["horas"] for a in por_peso["alocacoes"]}
    assert h_peso["Pesada"] >= h_peso["Media"] >= h_peso["Leve"]
    _checar_conservacao_exata(por_peso, 18.0)

    na_meta = gerar_plano_estudos(
        [
            {"nome": "Literatura", "peso": 2, "nota_atual": 9.0, "meta": 8.0},
            {"nome": "Redação", "peso": 4, "nota_atual": 8.0, "meta": 8.0},
        ],
        10.0,
    )
    assert na_meta["total_horas"] == 10.0 and na_meta["horas_nao_alocadas"] == 0.0
    _checar_conservacao_exata(na_meta, 10.0)


def test_integracao_min_max_redistribuicao_e_saturacao_total():
    # horas_max=0 e redistribuição de excesso
    r_red = gerar_plano_estudos(
        [
            {"nome": "ZeroMax", "peso": 10, "nota_atual": 0.0, "meta": 10.0, "horas_max": 0.0},
            {"nome": "Limitada", "peso": 10, "nota_atual": 0.0, "meta": 10.0, "horas_max": 3.0},
            {"nome": "Aberta", "peso": 1, "nota_atual": 7.0, "meta": 8.0, "horas_min": 2.0},
        ],
        12.0,
    )
    por_nome = {a["nome"]: a["horas"] for a in r_red["alocacoes"]}
    assert por_nome["ZeroMax"] == 0.0
    assert por_nome["Limitada"] <= 3.0
    assert por_nome["Aberta"] >= 9.0
    assert r_red["total_horas"] == 12.0 and r_red["horas_nao_alocadas"] == 0.0
    _checar_conservacao_exata(r_red, 12.0)

    # Todas saturadas -> horas_nao_alocadas exato
    r_sat = gerar_plano_estudos(
        [
            {"nome": "Zeta", "peso": 4, "nota_atual": 3.0, "meta": 9.0, "horas_min": 1.0, "horas_max": 4.0},
            {"nome": "Alfa", "peso": 2, "nota_atual": 5.0, "meta": 8.0, "horas_min": 1.0, "horas_max": 4.0},
        ],
        12.5,
    )
    assert [(a["nome"], a["horas"]) for a in r_sat["alocacoes"]] == [("Alfa", 4.0), ("Zeta", 4.0)]
    assert r_sat["total_horas"] == 8.0 and r_sat["horas_nao_alocadas"] == 4.5
    _checar_conservacao_exata(r_sat, 12.5)


def test_integracao_congeladas_conflitos_e_propagacao_erros():
    r_cong = gerar_plano_estudos(
        [
            {"nome": "Congelada", "peso": 10, "nota_atual": 0.0, "meta": 10.0, "congelada": True},
            {"nome": "Ativa", "peso": 1, "nota_atual": 6.0, "meta": 8.0},
        ],
        9.0,
    )
    assert [(a["nome"], a["horas"]) for a in r_cong["alocacoes"]] == [("Ativa", 9.0), ("Congelada", 0.0)]

    r_todas = gerar_plano_estudos(
        [
            {"nome": "Sociologia", "peso": 2, "nota_atual": 4.0, "meta": 8.0, "congelada": True},
            {"nome": "filosofia", "peso": 3, "nota_atual": 5.0, "meta": 8.0, "congelada": True},
        ],
        7.5,
    )
    assert r_todas["total_horas"] == 0.0 and r_todas["horas_nao_alocadas"] == 7.5
    assert [a["nome"] for a in r_todas["alocacoes"]] == ["filosofia", "Sociologia"]

    # Precedência TypeError sobre ValueError propagada no pipeline
    with pytest.raises(TypeError):
        gerar_plano_estudos(
            [
                {"nome": "A", "peso": -5, "nota_atual": 5.0, "meta": 8.0},
                {"nome": "B", "peso": 2, "nota_atual": 5.0, "meta": 8.0, "congelada": "sim"},
            ],
            10.0,
        )
    with pytest.raises(ValueError):
        gerar_plano_estudos(
            [{"nome": "A", "peso": 1, "nota_atual": 5, "meta": 8, "congelada": True, "horas_min": 1.0}],
            5.0,
        )


def test_integracao_orcamento_fracionario_pequeno_e_unicode():
    topicos = [
        {"nome": f"Tópico {i:02d}", "peso": 1, "nota_atual": 6 + i / 100, "meta": 8}
        for i in range(30)
    ]
    r_frac = gerar_plano_estudos(topicos, 0.17)
    horas = {a["nome"]: a["horas"] for a in r_frac["alocacoes"]}
    _checar_conservacao_exata(r_frac, 0.17)
    assert r_frac["total_horas"] == 0.17 and r_frac["horas_nao_alocadas"] == 0.0
    assert all(horas[f"Tópico {i:02d}"] >= horas[f"Tópico {i + 1:02d}"] for i in range(29))
    _checar_ordenacao(r_frac["alocacoes"])

    discs_u = [
        {"nome": f"Disciplina nº {i:02d} — Análise & Síntese", "peso": (i % 5) + 1, "nota_atual": i % 7, "meta": 8.0}
        for i in range(60)
    ]
    r_u = gerar_plano_estudos(discs_u, 40.0)
    assert len(r_u["alocacoes"]) == 60
    _checar_conservacao_exata(r_u, 40.0)
    _checar_ordenacao(r_u["alocacoes"])


def test_integracao_escala_entrada_grande_subprocesso():
    script = """
import sys, time
from decimal import Decimal
sys.path.insert(0, %r)
from planejador import gerar_plano_estudos

discs = [
    {
        "nome": f"Matéria_{i:05d}",
        "peso": (i %% 5) + 1,
        "nota_atual": float(i %% 8),
        "meta": 9.0,
        "horas_min": 0.5 if i %% 4 == 0 else 0.0,
        "horas_max": 10.0 if i %% 5 == 0 else None,
    }
    for i in range(5000)
]
t0 = time.perf_counter()
res = gerar_plano_estudos(discs, 100000.0, casas_decimais=2)
dt = time.perf_counter() - t0
assert len(res["alocacoes"]) == 5000
assert Decimal(str(res["total_horas"])) == Decimal("100000.00")
assert Decimal(str(res["horas_nao_alocadas"])) == Decimal("0.00")
assert dt < 10.0, f"Tempo excessivo: {dt:.2f}s"
""" % (str(RAIZ),)

    proc = subprocess.run([sys.executable, "-c", script], capture_output=True, encoding="utf-8", timeout=25)
    assert proc.returncode == 0, f"Falha no teste de escala:\nstdout={proc.stdout}\nstderr={proc.stderr}"


def test_integracao_invariantes_gerador_aleatorio_seed_fixa():
    rng = random.Random(202610)
    for cenario in range(25):
        n = rng.randint(1, 15)
        discs = []
        soma_min = Decimal("0")
        for i in range(n):
            congelada = rng.random() < 0.2
            h_min = Decimal("0") if congelada else Decimal(rng.choice(["0.0", "0.0", "0.5", "1.0", "1.5"]))
            h_max = None if rng.random() < 0.5 else (h_min + Decimal(str(round(rng.uniform(0.0, 4.0), 2)))).quantize(Decimal("0.01"))
            soma_min += h_min
            discs.append({
                "nome": f"Matéria_{cenario}_{i:02d}",
                "peso": rng.randint(1, 6),
                "nota_atual": round(rng.uniform(0.0, 10.0), 1),
                "meta": round(rng.uniform(5.0, 10.0), 1),
                "congelada": congelada,
                "horas_min": float(h_min),
                "horas_max": None if h_max is None else float(h_max),
            })

        extra = Decimal(str(round(rng.uniform(0.0, 20.0), 2)))
        orcamento = float((soma_min + extra).quantize(Decimal("0.01")))
        res = gerar_plano_estudos(discs, orcamento, casas_decimais=2)
        alocs = res["alocacoes"]
        assert len(alocs) == n
        _checar_ordenacao(alocs)
        _checar_conservacao_exata(res, orcamento, casas_decimais=2)

        por_nome = {a["nome"]: Decimal(str(a["horas"])) for a in alocs}
        cap_total = Decimal("0")
        todas_finitas = True
        for d in discs:
            h = por_nome[d["nome"]]
            if d["congelada"]:
                assert h == 0
            else:
                assert h >= Decimal(str(d["horas_min"]))
                if d["horas_max"] is not None:
                    hmax = Decimal(str(d["horas_max"]))
                    assert h <= hmax
                    cap_total += hmax
                else:
                    todas_finitas = False

        orc_dec = Decimal(str(orcamento))
        if todas_finitas and cap_total < orc_dec:
            assert Decimal(str(res["total_horas"])) == cap_total
            assert Decimal(str(res["horas_nao_alocadas"])) == orc_dec - cap_total
        else:
            assert Decimal(str(res["horas_nao_alocadas"])) == Decimal("0")


# ==============================================================================
# SEÇÃO 2 — TESTES POR ETAPA COM ENTRADAS FIXAS (11 testes = 50%)
# Cada módulo é testado isoladamente com entradas definidas no próprio teste.
# ==============================================================================


# --- Etapa 1: validacao.py (4 testes) ---


def test_etapa_validacao_contrato_normalizacao_e_defaults():
    nfd = unicodedata.normalize("NFD", "  Cálculo   I ")
    nfc = unicodedata.normalize("NFC", "Cálculo I")
    entrada = [
        {"nome": nfd, "peso": 3, "nota_atual": 5.5, "meta": 8.0},
        {"nome": "Física", "peso": 2, "nota_atual": 9.0, "meta": 8.0, "congelada": True},
        {"nome": "Química", "peso": 1.5, "nota_atual": 4.0, "meta": 7.0, "horas_min": 1.5, "horas_max": 4.0},
    ]
    copia = copy.deepcopy(entrada)
    out = validar_entrada(entrada, 10.005, casas_decimais=2)
    assert entrada == copia

    assert out["orcamento"] == Decimal("10.01")
    assert out["unidade"] == Decimal("0.01")
    assert out["casas_decimais"] == 2
    assert isinstance(out["orcamento"], Decimal) and isinstance(out["unidade"], Decimal)
    assert len(out["disciplinas"]) == 3

    d0, d1, d2 = out["disciplinas"]
    assert d0["nome"] == nfc and d0["peso"] == Decimal("3")
    assert d0["nota_atual"] == Decimal("5.5") and d0["meta"] == Decimal("8.0")
    assert d0["defasagem"] == Decimal("2.5") and d0["congelada"] is False
    assert d0["horas_min"] == Decimal("0.00") and d0["horas_max"] is None

    assert d1["defasagem"] == Decimal("0") and d1["congelada"] is True
    assert d1["horas_min"] == Decimal("0.00") and d1["horas_max"] == Decimal("0.00")

    assert d2["horas_min"] == Decimal("1.50") and d2["horas_max"] == Decimal("4.00")


def test_etapa_validacao_precedencia_type_error_sobre_value_error():
    base = {"nome": "Cálculo", "peso": 2, "nota_atual": 5.0, "meta": 8.0}

    # Precedência estrita: erro de valor antes + erro de tipo depois -> TypeError prevalece
    with pytest.raises(TypeError):
        validar_entrada([{**base, "peso": -5}, {**base, "nome": "B", "congelada": "sim"}], 10.0)
    with pytest.raises(TypeError):
        validar_entrada([{**base, "peso": True}], -10.0)
    with pytest.raises(TypeError):
        validar_entrada([base, "invalido"], 10.0, casas_decimais=99)

    for bad_list, h, casas in [
        ("nao-lista", 10.0, 2),
        ([base], True, 2),
        ([base], "10", 2),
        ([base], 10.0, True),
        ([base], 10.0, 2.0),
        ([{**base, "nome": 123}], 10.0, 2),
        ([{**base, "nota_atual": "5"}], 10.0, 2),
        ([{**base, "horas_min": False}], 10.0, 2),
        ([{**base, "horas_max": "4"}], 10.0, 2),
    ]:
        with pytest.raises(TypeError):
            validar_entrada(bad_list, h, casas_decimais=casas)


def test_etapa_validacao_valores_faixas_multiplos_e_duplicatas_nfc():
    base = {"nome": "Cálculo", "peso": 2, "nota_atual": 5.0, "meta": 8.0}
    nfd = unicodedata.normalize("NFD", "  Cálculo   I ")

    # Duplicata NFD vs NFC + casefold + espaços
    with pytest.raises(ValueError):
        validar_entrada(
            [
                {**base, "nome": nfd},
                {**base, "nome": "cálculo i"},
            ],
            10.0,
        )

    for invalido in [
        {**base, "nome": "   "},
        {**base, "peso": 0},
        {**base, "peso": -1},
        {**base, "nota_atual": -0.1},
        {**base, "nota_atual": 10.1},
        {**base, "meta": 11.0},
        {**base, "meta": float("nan")},
        {**base, "horas_min": -1.0},
        {**base, "horas_max": -0.5},
        {"nome": "SemMeta", "peso": 1, "nota_atual": 5.0},
    ]:
        with pytest.raises(ValueError):
            validar_entrada([invalido], 10.0)

    # Múltiplos exatos de unidade e faixas de casas_decimais / horas_disponiveis
    with pytest.raises(ValueError):
        validar_entrada([{**base, "horas_min": 0.5}], 5.0, casas_decimais=0)
    with pytest.raises(ValueError):
        validar_entrada([{**base, "horas_max": 1.005}], 5.0, casas_decimais=2)
    for casas_inv in (-1, 5):
        with pytest.raises(ValueError):
            validar_entrada([base], 5.0, casas_decimais=casas_inv)
    for h_inv in (-1.0, float("inf"), float("nan")):
        with pytest.raises(ValueError):
            validar_entrada([base], h_inv)


def test_etapa_validacao_conflitos_cruzados_e_lista_vazia():
    vazio = validar_entrada([], 7.5, casas_decimais=1)
    assert vazio == {
        "orcamento": Decimal("7.5"),
        "unidade": Decimal("0.1"),
        "casas_decimais": 1,
        "disciplinas": [],
    }

    # Soma exata em Decimal: 0.1 + 0.2 == 0.3 (deve aceitar sem erro de ponto flutuante)
    ok = validar_entrada(
        [
            {"nome": "A", "peso": 1, "nota_atual": 5, "meta": 8, "horas_min": 0.1},
            {"nome": "B", "peso": 1, "nota_atual": 5, "meta": 8, "horas_min": 0.2},
        ],
        0.3,
        casas_decimais=1,
    )
    assert ok["orcamento"] == Decimal("0.3")

    with pytest.raises(ValueError):
        validar_entrada(
            [{"nome": "A", "peso": 1, "nota_atual": 5, "meta": 8, "horas_min": 4.0, "horas_max": 2.0}],
            10.0,
        )
    with pytest.raises(ValueError):
        validar_entrada(
            [{"nome": "A", "peso": 1, "nota_atual": 5, "meta": 8, "congelada": True, "horas_min": 0.5}],
            5.0,
        )
    with pytest.raises(ValueError):
        validar_entrada(
            [
                {"nome": "A", "peso": 1, "nota_atual": 5, "meta": 8, "horas_min": 3.0},
                {"nome": "B", "peso": 1, "nota_atual": 5, "meta": 8, "horas_min": 2.01},
            ],
            5.0,
        )


# --- Etapa 2: alocador.py (4 testes) ---


def test_etapa_alocador_maiores_restos_desempate_4_niveis():
    unid = Decimal("0.01")

    # Nível 1: maior resto vence mesmo com menor defasagem/peso
    d_n1 = [
        _disc_validada("MenorResto", "10", "0", "10"),
        _disc_validada("MaiorResto", "1", "7", "8"),
    ]
    res1 = quantizar_maiores_restos(d_n1, [Decimal("0.502"), Decimal("0.508")], Decimal("1.01"), unid)
    assert res1 == [Decimal("0.50"), Decimal("0.51")]

    # Nível 2: resto empatado -> maior defasagem vence
    d_n2 = [
        _disc_validada("DefBaixa", "10", "7", "8"),
        _disc_validada("DefAlta", "1", "2", "8"),
    ]
    res2 = quantizar_maiores_restos(d_n2, [Decimal("0.505"), Decimal("0.505")], Decimal("1.01"), unid)
    assert res2 == [Decimal("0.50"), Decimal("0.51")]

    # Nível 3: resto e defasagem empatados -> maior peso vence
    d_n3 = [
        _disc_validada("PesoMenor", "2", "5", "8"),
        _disc_validada("PesoMaior", "5", "5", "8"),
    ]
    res3 = quantizar_maiores_restos(d_n3, [Decimal("0.505"), Decimal("0.505")], Decimal("1.01"), unid)
    assert res3 == [Decimal("0.50"), Decimal("0.51")]

    # Nível 4: resto, defasagem e peso empatados -> menor (nome.casefold(), nome) vence
    d_n4 = [
        _disc_validada("Beta", "3", "5", "8"),
        _disc_validada("alfa", "3", "5", "8"),
    ]
    res4 = quantizar_maiores_restos(d_n4, [Decimal("0.505"), Decimal("0.505")], Decimal("1.01"), unid)
    assert res4 == [Decimal("0.50"), Decimal("0.51")]


def test_etapa_alocador_maiores_restos_teto_congelada_e_erros():
    unid = Decimal("0.01")
    discs = [
        _disc_validada("NoTeto", "10", "0", "10", horas_max="0.50"),
        _disc_validada("Cong", "10", "0", "10", congelada=True),
        _disc_validada("Livre", "1", "7", "8"),
    ]
    copia = copy.deepcopy(discs)
    res = quantizar_maiores_restos(
        discs,
        [Decimal("0.509"), Decimal("0.009"), Decimal("0.501")],
        Decimal("1.01"),
        unid,
    )
    assert discs == copia
    assert res == [Decimal("0.50"), Decimal("0.00"), Decimal("0.51")]

    # Erros de junção em quantizar_maiores_restos
    with pytest.raises(TypeError):
        quantizar_maiores_restos(discs, [0.5, 0.0, 0.5], Decimal("1.00"), unid)
    with pytest.raises(TypeError):
        quantizar_maiores_restos(discs, [Decimal("0.5"), Decimal("0"), Decimal("0.5")], 1.0, unid)
    with pytest.raises(ValueError):
        quantizar_maiores_restos(discs, [Decimal("0.5")], Decimal("1.00"), unid)
    with pytest.raises(ValueError):
        quantizar_maiores_restos(discs[:1], [Decimal("0.50")], Decimal("0.505"), unid)
    with pytest.raises(ValueError):
        quantizar_maiores_restos(discs[:1], [Decimal("0.60")], Decimal("0.50"), unid)
    with pytest.raises(ValueError):
        # 2 unidades residuais, mas apenas 1 elegível (máximo +1 por disciplina)
        quantizar_maiores_restos(discs, [Decimal("0.50"), Decimal("0.00"), Decimal("0.50")], Decimal("1.02"), unid)


def test_etapa_alocador_horas_contrato_conservacao_e_saturacao():
    # Lista vazia
    vazio = alocar_horas({"orcamento": Decimal("8.00"), "unidade": Decimal("0.01"), "casas_decimais": 2, "disciplinas": []})
    assert vazio == {"total_horas": Decimal("0.00"), "horas_nao_alocadas": Decimal("8.00"), "itens": []}

    # Saturação parcial (redistribuição) + conservação exata em Decimal
    dados_parcial = {
        "orcamento": Decimal("10.00"),
        "unidade": Decimal("0.01"),
        "casas_decimais": 2,
        "disciplinas": [
            _disc_validada("Teto", "10", "0", "10", horas_max="3.00"),
            _disc_validada("Cong", "5", "2", "9", congelada=True),
            _disc_validada("LivreA", "2", "5", "8", horas_min="1.00"),
            _disc_validada("LivreB", "2", "5", "8", horas_min="1.00"),
        ],
    }
    copia = copy.deepcopy(dados_parcial)
    res_p = alocar_horas(dados_parcial)
    assert dados_parcial == copia
    assert res_p["total_horas"] == Decimal("10.00")
    assert res_p["horas_nao_alocadas"] == Decimal("0.00")
    por_nome = {it["nome"]: it["horas"] for it in res_p["itens"]}
    assert por_nome["Cong"] == Decimal("0.00")
    assert por_nome["Teto"] == Decimal("3.00")
    assert por_nome["LivreA"] == Decimal("3.50") and por_nome["LivreB"] == Decimal("3.50")
    assert sum(it["horas"] for it in res_p["itens"]) == res_p["total_horas"]

    # Saturação total -> horas_nao_alocadas exato
    dados_sat = {
        "orcamento": Decimal("12.50"),
        "unidade": Decimal("0.01"),
        "casas_decimais": 2,
        "disciplinas": [
            _disc_validada("A", "3", "4", "8", horas_max="4.00"),
            _disc_validada("B", "2", "5", "8", horas_max="3.50"),
        ],
    }
    res_s = alocar_horas(dados_sat)
    assert res_s["total_horas"] == Decimal("7.50")
    assert res_s["horas_nao_alocadas"] == Decimal("5.00")
    assert {it["nome"]: it["horas"] for it in res_s["itens"]} == {"A": Decimal("4.00"), "B": Decimal("3.50")}


def test_etapa_alocador_horas_validacao_defensiva_juncao():
    disc_ok = _disc_validada("Cálculo", "2", "5", "8")
    base = {"orcamento": Decimal("5.00"), "unidade": Decimal("0.01"), "casas_decimais": 2, "disciplinas": [disc_ok]}

    # TypeError na junção
    for ruim in [
        "nao-dict",
        {**base, "orcamento": 5.0},
        {**base, "unidade": 0.01},
        {**base, "disciplinas": "nao-lista"},
        {**base, "disciplinas": [{**disc_ok, "peso": 2}]},
        {**base, "disciplinas": [{**disc_ok, "congelada": "nao"}]},
    ]:
        with pytest.raises(TypeError):
            alocar_horas(ruim)

    # ValueError na junção: chave ausente, nome não normalizado NFC/espaços, duplicata, múltiplos, conflitos
    nfd = unicodedata.normalize("NFD", "Cálculo")
    for ruim_val in [
        {"orcamento": Decimal("5.00"), "unidade": Decimal("0.01")},
        {**base, "orcamento": Decimal("5.005")},
        {**base, "unidade": Decimal("0")},
        {**base, "disciplinas": [{**disc_ok, "nome": nfd}]},
        {**base, "disciplinas": [{**disc_ok, "nome": "  Cálculo  "}]},
        {**base, "disciplinas": [disc_ok, {**disc_ok, "nome": "cálculo"}]},
        {**base, "disciplinas": [{**disc_ok, "horas_min": Decimal("0.005")}]},
        {**base, "disciplinas": [{**disc_ok, "congelada": True, "horas_min": Decimal("1.00")}]},
        {**base, "disciplinas": [{**disc_ok, "horas_min": Decimal("6.00")}]},
    ]:
        with pytest.raises(ValueError):
            alocar_horas(ruim_val)


# --- Etapa 3: planejador.py (3 testes) ---


def test_etapa_planejador_montar_plano_ordenacao_conversao_e_imutabilidade():
    aloc = {
        "total_horas": Decimal("10.0003"),
        "horas_nao_alocadas": Decimal("0.5000"),
        "itens": [
            {"nome": "Delta", "horas": Decimal("0.0000"), "defasagem": Decimal("0"), "peso": Decimal("2"), "congelada": True},
            {"nome": "Gama", "horas": Decimal("5.0001"), "defasagem": Decimal("3"), "peso": Decimal("3"), "congelada": False},
            {"nome": "beta", "horas": Decimal("0.0000"), "defasagem": Decimal("1"), "peso": Decimal("1"), "congelada": False},
            {"nome": "alfa", "horas": Decimal("5.0002"), "defasagem": Decimal("4"), "peso": Decimal("4"), "congelada": False},
        ],
    }
    copia = copy.deepcopy(aloc)
    plano = montar_plano(aloc)
    assert aloc == copia

    assert isinstance(plano["total_horas"], float) and plano["total_horas"] == 10.0003
    assert isinstance(plano["horas_nao_alocadas"], float) and plano["horas_nao_alocadas"] == 0.5
    assert [(a["nome"], a["horas"]) for a in plano["alocacoes"]] == [
        ("alfa", 5.0002),
        ("Gama", 5.0001),
        ("beta", 0.0),
        ("Delta", 0.0),
    ]
    for a in plano["alocacoes"]:
        assert set(a.keys()) == {"nome", "horas", "prioridade"}
        assert isinstance(a["horas"], float)
        assert isinstance(a["prioridade"], str) and a["prioridade"].strip() != ""


def test_etapa_planejador_montar_plano_vazio_e_zero_horas():
    vazio = montar_plano({"total_horas": Decimal("0.00"), "horas_nao_alocadas": Decimal("12.50"), "itens": []})
    assert vazio == {"total_horas": 0.0, "horas_nao_alocadas": 12.5, "alocacoes": []}

    zeros = montar_plano({
        "total_horas": Decimal("0.00"),
        "horas_nao_alocadas": Decimal("0.00"),
        "itens": [
            {"nome": "Zeta", "horas": Decimal("0.00"), "defasagem": Decimal("2"), "peso": Decimal("2"), "congelada": False},
            {"nome": "alfa", "horas": Decimal("0.00"), "defasagem": Decimal("0"), "peso": Decimal("1"), "congelada": True},
        ],
    })
    assert zeros["total_horas"] == 0.0 and zeros["horas_nao_alocadas"] == 0.0
    assert [(a["nome"], a["horas"]) for a in zeros["alocacoes"]] == [("alfa", 0.0), ("Zeta", 0.0)]


def test_etapa_planejador_montar_plano_validacao_defensiva_juncao():
    item_ok = {"nome": "A", "horas": Decimal("4.00"), "defasagem": Decimal("2"), "peso": Decimal("3"), "congelada": False}
    base = {"total_horas": Decimal("4.00"), "horas_nao_alocadas": Decimal("1.00"), "itens": [item_ok]}

    for ruim_tipo in [
        "nao-dict",
        {**base, "total_horas": 4.0},
        {**base, "horas_nao_alocadas": 1.0},
        {**base, "itens": "nao-lista"},
        {**base, "itens": [{**item_ok, "horas": 4.0}]},
        {**base, "itens": [{**item_ok, "congelada": 0}]},
    ]:
        with pytest.raises(TypeError):
            montar_plano(ruim_tipo)

    for ruim_val in [
        {"total_horas": Decimal("4.00"), "itens": [item_ok]},
        {**base, "total_horas": Decimal("4.01")},  # viola conservação sum(horas) == total_horas
        {**base, "horas_nao_alocadas": Decimal("-0.50")},
        {**base, "itens": [{**item_ok, "nome": "  "}]},
        {**base, "itens": [{**item_ok, "peso": Decimal("0")}]},
        {**base, "itens": [{**item_ok, "horas": Decimal("NaN")}]},
    ]:
        with pytest.raises(ValueError):
            montar_plano(ruim_val)
