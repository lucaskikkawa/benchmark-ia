import copy
from decimal import Decimal, ROUND_HALF_EVEN
import json
from pathlib import Path
import random
import subprocess
import sys
import os
import unicodedata

import pytest

from boletim import avaliar_aluno
from fechamento import fechar_turma
from leitor import carregar_turma, normalizar_texto

CABECALHO = "aluno,presencas,total_aulas,faltas_abonadas,nota_recuperacao,codigo,nota,peso,obrigatoria,dias_atraso"
RAIZ_TRABALHO = Path(__file__).resolve().parent.parent
ENV_UTF8 = dict(os.environ, PYTHONIOENCODING="utf-8")


def _gravar_csv(tmp_path: Path, nome: str, linhas: list[str], bom: bool = False) -> Path:
    caminho = tmp_path / nome
    conteudo = "\n".join([CABECALHO, *linhas]) + "\n"
    caminho.write_text(conteudo, encoding="utf-8-sig" if bom else "utf-8")
    return caminho


# --- TESTES DE INTEGRACAO (14/25 = 56%) ---


def test_integracao_fechamento_turma_basico_e_resumo(tmp_path):
    csv_path = _gravar_csv(tmp_path, "turma.csv", [
        # Ana: aprovado direto (media 8.5, freq 90.0)
        "Ana,18,20,0,,P1,8.0,1,false,0",
        "Ana,18,20,0,,P2,9.0,1,false,0",
        # Bruno: media_ini 5.0, rec 8.0 substitui 4.0 -> media_final 7.0 -> aprovado_recuperacao
        "Bruno,16,20,0,8.0,P1,4.0,1,false,0",
        "Bruno,16,20,0,8.0,P2,6.0,1,false,0",
        # Carla: sem rec, media 5.5 -> recuperacao
        "Carla,18,20,0,,P1,5.5,1,false,0",
        # Diego: sem rec, media 4.0 -> reprovado_nota
        "Diego,18,20,0,,P1,4.0,1,false,0",
        # Eva: media 9.5, mas freq 70.0 -> reprovado_falta
        "Eva,14,20,0,10.0,P1,9.5,1,false,0",
    ])
    res = fechar_turma(csv_path)
    nomes_ordenados = [a["aluno"] for a in res["alunos"]]
    assert nomes_ordenados == ["Eva", "Ana", "Bruno", "Carla", "Diego"]
    assert res["resumo"] == {
        "total_alunos": 5,
        # (9.5 + 8.5 + 7.0 + 5.5 + 4.0) / 5 = 34.5 / 5 = 6.90
        "media_turma": 6.9,
        # 2 aprovados (Ana + Bruno) / 5 = 40.00%
        "taxa_aprovacao": 40.0,
        "contagem_situacoes": {
            "aprovado": 1,
            "aprovado_recuperacao": 1,
            "recuperacao": 1,
            "reprovado_nota": 1,
            "reprovado_falta": 1,
        },
        # Eva está reprovada por falta -> destaque é Ana!
        "destaque": "Ana",
    }


def test_integracao_bom_nfc_casefold_e_booleanos_csv(tmp_path):
    joao_nfd = unicodedata.normalize("NFD", "João   Silva")
    joao_nfc_lower = unicodedata.normalize("NFC", "joão silva")
    csv_path = _gravar_csv(
        tmp_path,
        "bom.csv",
        [
            f"  {joao_nfd} ,19,20,,,P1,2.0,1,false,0",
            f" {joao_nfc_lower} ,19,20,0,,P2,10.0,3,0,",
            "Maria,18,20,0,,P1,2.5,1,sim,0",
            "Maria,18,20,0,,P2,10.0,3,não,0",
        ],
        bom=True,
    )
    res = fechar_turma(csv_path)
    por_nome = {a["aluno"]: a for a in res["alunos"]}
    # Nome preservado em NFC com espaços colapsados da 1a ocorrência
    assert "João Silva" in por_nome
    assert len(por_nome) == 2
    # João: P1 tem obrigatoria=false ("false") -> media (2+30)/4 = 8.0 -> aprovado!
    assert por_nome["João Silva"]["media_final"] == 8.0
    assert por_nome["João Silva"]["situacao"] == "aprovado"
    # Maria: P1 tem obrigatoria=true ("sim") com nota 2.5 < 3.0 -> pendência -> recuperacao!
    assert por_nome["Maria"]["media_inicial"] == 8.1
    assert por_nome["Maria"]["situacao"] == "recuperacao"
    assert res["resumo"]["destaque"] == "João Silva"


def test_integracao_destaque_ignora_reprovado_falta_e_desempata_por_bonus(tmp_path):
    csv_path = _gravar_csv(tmp_path, "destaque.csv", [
        # Alice: media 10.0 mas 70% freq -> reprovado_falta (não pode ser destaque!)
        "Alice,14,20,0,,P1,10.0,1,false,0",
        # Bruno: 19/20 (95%), sem atraso -> bonus +0.5 -> 7.5 + 0.5 = 8.0, freq 95.0, bonus=True
        "Bruno,19,20,0,,P1,7.5,1,false,0",
        # Artur: 18/20 + 1 abono = 95% freq, mas freq_real=90% -> sem bonus -> media 8.0, freq 95.0, bonus=False
        "Artur,18,20,1,,P1,8.0,1,false,0",
    ])
    res = fechar_turma(csv_path, bonus_assiduidade=True)
    # Na lista de alunos: Alice (10.0), depois Artur e Bruno empatados (8.0, 95.0) -> Artur antes de Bruno por nome
    assert [a["aluno"] for a in res["alunos"]] == ["Alice", "Artur", "Bruno"]
    # No destaque: Alice está reprovada; entre Artur e Bruno (mesma media 8.0 e freq 95.0), Bruno tem bonus=True!
    assert res["resumo"]["destaque"] == "Bruno"
    assert res["resumo"]["taxa_aprovacao"] == 66.67


def test_integracao_atraso_descarte_libera_bonus_e_afeta_turma(tmp_path):
    csv_path = _gravar_csv(tmp_path, "atraso.csv", [
        # Bia: P1 atrasada (5.0 - 2*0.5 = 4.0) opcional, P2 pontual 6.5 -> com descarte P1 sai e libera bonus -> 7.0 aprovado!
        "Bia,20,20,0,,P1,5.0,1,false,2",
        "Bia,20,20,0,,P2,6.5,1,false,0",
        # Caio: P1 atrasada (5.0 - 1*0.5 = 4.5) OBRIGATORIA -> P1 não é descartada, descarta P2 (6.5) -> resta P1 atrasada (4.5, sem bonus)!
        "Caio,20,20,0,,P1,5.0,1,true,1",
        "Caio,20,20,0,,P2,6.5,1,false,0",
    ])
    sem_desc = fechar_turma(csv_path, descartar_menor=False, bonus_assiduidade=True)
    assert sem_desc["resumo"]["taxa_aprovacao"] == 0.0
    assert sem_desc["resumo"]["destaque"] is None

    com_desc = fechar_turma(csv_path, descartar_menor=True, bonus_assiduidade=True)
    por_nome = {a["aluno"]: a for a in com_desc["alunos"]}
    assert por_nome["Bia"]["bonus_aplicado"] is True
    assert por_nome["Bia"]["media_final"] == 7.0
    assert por_nome["Bia"]["situacao"] == "aprovado"
    assert por_nome["Caio"]["bonus_aplicado"] is False
    assert por_nome["Caio"]["media_final"] == 4.5
    assert com_desc["resumo"]["taxa_aprovacao"] == 50.0
    assert com_desc["resumo"]["media_turma"] == 5.75
    assert com_desc["resumo"]["destaque"] == "Bia"


def test_integracao_pendencia_obrigatoria_e_teto_recuperacao(tmp_path):
    csv_path = _gravar_csv(tmp_path, "teto.csv", [
        # Lara: obrig P1=2.0 (peso 1), P2=10.0 (peso 4) -> media_ini=8.4; rec=5.0 -> 9.0, teto=7.0 não pode reduzir abaixo de 8.4!
        "Lara,10,10,0,5.0,P1,2.0,1,true,0",
        "Lara,10,10,0,5.0,P2,10.0,4,false,0",
        # Neto: P1=2.0, P2=6.0 -> media_ini=4.0; rec=10.0 -> 8.0, limitado a teto=7.0!
        "Neto,10,10,0,10.0,P1,2.0,1,false,0",
        "Neto,10,10,0,10.0,P2,6.0,1,false,0",
    ])
    res = fechar_turma(csv_path, teto_recuperacao=7.0)
    por_nome = {a["aluno"]: a for a in res["alunos"]}
    assert por_nome["Lara"]["media_inicial"] == 8.4
    assert por_nome["Lara"]["media_final"] == 8.4
    assert por_nome["Lara"]["situacao"] == "aprovado_recuperacao"
    assert por_nome["Neto"]["media_final"] == 7.0
    assert por_nome["Neto"]["situacao"] == "aprovado_recuperacao"
    assert res["resumo"]["media_turma"] == 7.7
    assert res["resumo"]["taxa_aprovacao"] == 100.0


def test_integracao_faltas_abonadas_salva_frequencia_mas_nao_concede_bonus(tmp_path):
    csv_path = _gravar_csv(tmp_path, "abono.csv", [
        # Salva frequência: 14+1 / 20 = 75.00% -> aprovado
        "Lia,14,20,1,,P1,7.0,1,false,0",
        # Abono eleva para 100%, mas freq_real = 90% < 95% -> sem bônus -> 6.5 recuperacao
        "Rui,18,20,2,,P1,6.5,1,false,0",
    ])
    res = fechar_turma(csv_path, bonus_assiduidade=True)
    por_nome = {a["aluno"]: a for a in res["alunos"]}
    assert por_nome["Lia"]["frequencia"] == 75.0
    assert por_nome["Lia"]["situacao"] == "aprovado"
    assert por_nome["Rui"]["frequencia"] == 100.0
    assert por_nome["Rui"]["bonus_aplicado"] is False
    assert por_nome["Rui"]["situacao"] == "recuperacao"
    assert res["resumo"]["destaque"] == "Lia"


def test_integracao_arredondamento_half_up_vs_half_even_ponta_a_ponta(tmp_path):
    csv_path = _gravar_csv(tmp_path, "arred.csv", [
        # A1: (6.8+6.9)/2 = 6.85 -> half_up=6.9, half_even=6.8; freq 14997/20000 = 74.985% -> 74.99 vs 74.98
        "A1,14997,20000,0,,P1,6.8,1,false,0",
        "A1,14997,20000,0,,P2,6.9,1,false,0",
        # A2: media 7.0 -> media_turma: (6.9+7.0)/2 = 6.95 (half_up=6.95) vs (6.8+7.0)/2 = 6.90
        "A2,20,20,0,,P1,7.0,1,false,0",
        # A3: media 7.0 -> media_turma com 4 alunos abaixo gera .xx5 exato!
        "A3,20,20,0,,P1,7.0,1,false,0",
        "A4,20,20,0,,P1,7.2,1,false,0",
    ])
    # half_up: medias [6.9, 7.0, 7.0, 7.2] -> soma 28.1 / 4 = 7.025 -> 7.03
    # half_even: medias [6.8, 7.0, 7.0, 7.2] -> soma 28.0 / 4 = 7.00
    r_up = fechar_turma(csv_path, arredondamento="half_up")
    r_ev = fechar_turma(csv_path, arredondamento="half_even")
    a1_up = next(a for a in r_up["alunos"] if a["aluno"] == "A1")
    a1_ev = next(a for a in r_ev["alunos"] if a["aluno"] == "A1")
    assert (a1_up["media_final"], a1_up["frequencia"]) == (6.9, 74.99)
    assert (a1_ev["media_final"], a1_ev["frequencia"]) == (6.8, 74.98)
    assert r_up["resumo"]["media_turma"] == 7.03
    assert r_ev["resumo"]["media_turma"] == 7.0


def test_integracao_turma_vazia_apenas_cabecalho_e_sem_aprovados(tmp_path):
    vazio = _gravar_csv(tmp_path, "vazio.csv", ["", "   "])
    res_v = fechar_turma(vazio)
    assert res_v == {
        "alunos": [],
        "resumo": {
            "total_alunos": 0,
            "media_turma": None,
            "taxa_aprovacao": None,
            "contagem_situacoes": {
                "aprovado": 0,
                "aprovado_recuperacao": 0,
                "recuperacao": 0,
                "reprovado_nota": 0,
                "reprovado_falta": 0,
            },
            "destaque": None,
        },
    }

    sem_aprov = _gravar_csv(tmp_path, "rep.csv", [
        "A,10,20,0,,P1,9.0,1,false,0",
        "B,20,20,0,,P1,3.0,1,false,0",
    ])
    res_r = fechar_turma(sem_aprov)
    assert res_r["resumo"]["taxa_aprovacao"] == 0.0
    assert res_r["resumo"]["destaque"] is None


def test_integracao_cli_subprocesso_stdout_todas_flags(tmp_path):
    csv_path = _gravar_csv(tmp_path, "cli.csv", [
        "João,19,20,0,8.9,P0,4.0,2,false,4",
        "João,19,20,0,8.9,P1,2.5,1,true,0",
        "João,19,20,0,8.9,P2,7.4,3,false,0",
    ])
    proc = subprocess.run(
        [
            sys.executable,
            str(RAIZ_TRABALHO / "fechamento.py"),
            str(csv_path),
            "--descartar-menor",
            "--bonus",
            "--teto-recuperacao",
            "7.25",
            "--arredondamento",
            "half_even",
        ],
        capture_output=True,
        encoding="utf-8",
        env=ENV_UTF8,
        timeout=10,
    )
    assert proc.returncode == 0, proc.stderr
    dados = json.loads(proc.stdout)
    assert dados["alunos"] == [{
        "aluno": "João",
        "media_inicial": 6.7,
        "media_final": 7.2,
        "frequencia": 95.0,
        "situacao": "aprovado_recuperacao",
        "bonus_aplicado": True,
        "recuperacao_aplicada": True,
    }]
    assert dados["resumo"]["destaque"] == "João"
    assert dados["resumo"]["taxa_aprovacao"] == 100.0


def test_integracao_cli_subprocesso_flag_saida_arquivo_json(tmp_path):
    csv_path = _gravar_csv(tmp_path, "cli_out.csv", [
        "Conceição,20,20,0,,P1,8.5,1,false,0",
    ])
    saida_json = tmp_path / "relatorio.json"
    proc = subprocess.run(
        [
            sys.executable,
            str(RAIZ_TRABALHO / "fechamento.py"),
            str(csv_path),
            "--saida",
            str(saida_json),
        ],
        capture_output=True,
        encoding="utf-8",
        env=ENV_UTF8,
        timeout=10,
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == ""
    conteudo = saida_json.read_text(encoding="utf-8")
    assert "Conceição" in conteudo
    dados = json.loads(conteudo)
    assert dados["resumo"]["destaque"] == "Conceição"


def test_integracao_cli_subprocesso_erros_retornam_codigo_1(tmp_path):
    script = str(RAIZ_TRABALHO / "fechamento.py")
    # 1. Arquivo inexistente
    p1 = subprocess.run([sys.executable, script, str(tmp_path / "nao_existe.csv")], capture_output=True, encoding="utf-8", env=ENV_UTF8, timeout=10)
    assert p1.returncode == 1 and p1.stderr.strip()

    # 2. Metadados divergentes para o mesmo aluno
    csv_div = _gravar_csv(tmp_path, "div.csv", [
        "Ana,18,20,0,,P1,7.0,1,false,0",
        "ana,17,20,0,,P2,8.0,1,false,0",
    ])
    p2 = subprocess.run([sys.executable, script, str(csv_div)], capture_output=True, encoding="utf-8", env=ENV_UTF8, timeout=10)
    assert p2.returncode == 1 and p2.stderr.strip()

    # 3. Arredondamento inválido
    csv_ok = _gravar_csv(tmp_path, "ok.csv", ["Ana,18,20,0,,P1,7.0,1,false,0"])
    p3 = subprocess.run(
        [sys.executable, script, str(csv_ok), "--arredondamento", "floor"],
        capture_output=True, text=True, timeout=10,
    )
    assert p3.returncode == 1 and p3.stderr.strip()


def test_integracao_propagacao_erro_metadados_e_codigo_duplicado_no_fechamento(tmp_path):
    # Código duplicado após NFC+casefold no mesmo aluno -> ValueError
    dup = _gravar_csv(tmp_path, "dup.csv", [
        "Ana,20,20,0,,Av 1,7.0,1,false,0",
        "ANA,20,20,0,,av   1,8.0,1,false,0",
    ])
    with pytest.raises(ValueError):
        fechar_turma(dup)

    # Mesmo código em alunos diferentes -> válido!
    ok = _gravar_csv(tmp_path, "compartilhado.csv", [
        "Ana,20,20,0,,P1,8.0,1,false,0",
        "Beto,20,20,0,,P1,7.0,1,false,0",
    ])
    res = fechar_turma(ok)
    assert res["resumo"]["total_alunos"] == 2

    # Arredondamento inválido mesmo em CSV vazio -> ValueError
    vazio = _gravar_csv(tmp_path, "v.csv", [])
    with pytest.raises(ValueError):
        fechar_turma(vazio, arredondamento="invalido")


def test_integracao_invariantes_oraculo_lote_turma_seed_fixa(tmp_path):
    rng = random.Random(20261206)
    linhas: list[str] = []
    for idx in range(40):
        nome = f"Aluno_{idx:02d}"
        total_aulas = rng.choice([20, 40, 60])
        presencas = rng.randint(10, total_aulas)
        abonadas = rng.randint(0, min(3, total_aulas - presencas))
        rec = rng.choice(["", "4.0", "6.5", "8.0", "9.5"])
        n_av = rng.randint(2, 5)
        for k in range(n_av):
            nota = rng.choice([1.5, 2.5, 3.0, 5.0, 6.5, 7.5, 9.0, 10.0])
            peso = rng.choice([1, 1.5, 2, 3])
            obrig = rng.choice(["false", "false", "true"])
            atraso = rng.choice([0, 0, 1, 2])
            linhas.append(f"{nome},{presencas},{total_aulas},{abonadas},{rec},AV{k},{nota},{peso},{obrig},{atraso}")

    csv_path = _gravar_csv(tmp_path, "lote.csv", linhas)
    res = fechar_turma(csv_path, descartar_menor=True, bonus_assiduidade=True, teto_recuperacao=8.0, arredondamento="half_even")
    alunos = res["alunos"]
    resumo = res["resumo"]

    assert resumo["total_alunos"] == 40
    assert len(alunos) == 40
    assert sum(resumo["contagem_situacoes"].values()) == 40
    assert set(resumo["contagem_situacoes"].keys()) == {
        "aprovado", "aprovado_recuperacao", "recuperacao", "reprovado_nota", "reprovado_falta",
    }

    # Verifica ordenação de alunos
    chaves = [(-a["media_final"], -a["frequencia"], a["aluno"].casefold(), a["aluno"]) for a in alunos]
    assert chaves == sorted(chaves)

    # Verifica oráculo exato para media_turma e taxa_aprovacao
    soma_m = sum((Decimal(str(a["media_final"])) for a in alunos), Decimal("0"))
    assert resumo["media_turma"] == float((soma_m / Decimal(40)).quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN))
    aprov = [a for a in alunos if a["situacao"] in {"aprovado", "aprovado_recuperacao"}]
    assert resumo["taxa_aprovacao"] == float(
        ((Decimal(len(aprov)) / Decimal(40)) * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN)
    )
    if aprov:
        assert resumo["destaque"] in {a["aluno"] for a in aprov}
    else:
        assert resumo["destaque"] is None

    for a in alunos:
        assert 0.0 <= a["media_inicial"] <= a["media_final"] <= 10.0
        if a["frequencia"] < 75.0:
            assert a["situacao"] == "reprovado_falta"


def test_integracao_desempenho_linear_em_subprocesso(tmp_path):
    linhas = [f"AlunoGrande,20,20,0,,AV{i},{2.0 if i == 12000 else 8.0},1,false,0" for i in range(24000)]
    csv_path = _gravar_csv(tmp_path, "grande.csv", linhas)
    script = f"""
import time
from fechamento import fechar_turma
t0 = time.perf_counter()
res = fechar_turma({str(csv_path)!r}, descartar_menor=True, bonus_assiduidade=True)
dt = time.perf_counter() - t0
assert res["resumo"]["total_alunos"] == 1
assert res["alunos"][0]["media_final"] == 8.5
assert res["alunos"][0]["situacao"] == "aprovado"
assert dt < 10.0, f"Fechamento demorou {{dt:.3f}} s"
"""
    proc = subprocess.run(
        [sys.executable, "-c", script], cwd=RAIZ_TRABALHO, capture_output=True,
        encoding="utf-8", env=ENV_UTF8, timeout=25,
    )
    assert proc.returncode == 0, proc.stderr


# --- TESTES DE CONTRATO E BORDAS DOS MODULOS (11/25 = 44%) ---


def test_contrato_leitor_normalizacao_e_erros_csv(tmp_path):
    assert normalizar_texto("  Aça\u0303o\t  Final ") == unicodedata.normalize("NFC", "Ação Final")
    with pytest.raises(ValueError):
        normalizar_texto("   ")
    with pytest.raises(ValueError):
        normalizar_texto(123)  # type: ignore[arg-type]

    # Cabeçalho errado
    p_cab = tmp_path / "cab.csv"
    p_cab.write_text("nome,nota\nAna,8\n", encoding="utf-8")
    with pytest.raises(ValueError):
        carregar_turma(p_cab)

    # Número de colunas inválido
    p_col = _gravar_csv(tmp_path, "col.csv", ["Ana,10,10,0,,P1,8.0,1"])
    with pytest.raises(ValueError):
        carregar_turma(p_col)

    # Booleano inválido e float não finito
    p_bool = _gravar_csv(tmp_path, "bool.csv", ["Ana,10,10,0,,P1,8.0,1,talvez,0"])
    with pytest.raises(ValueError):
        carregar_turma(p_bool)

    p_nan = _gravar_csv(tmp_path, "nan.csv", ["Ana,10,10,0,,P1,nan,1,false,0"])
    with pytest.raises(ValueError):
        carregar_turma(p_nan)


def test_contrato_boletim_recuperacao_peso_zero_e_recuperavel_false():
    # Menor nota recuperavel=False -> recuperação escolhe a 2a menor recuperável
    avs = [
        {"nota": 2.0, "peso": 1, "recuperavel": False},
        {"nota": 4.0, "peso": 1, "recuperavel": True},
        {"nota": 8.0, "peso": 2, "recuperavel": True},
    ]
    r1 = avaliar_aluno(avs, 10, 10, nota_recuperacao=8.0)
    assert (r1["media_inicial"], r1["media_final"], r1["recuperacao_aplicada"], r1["situacao"]) == (5.5, 6.5, True, "aprovado_recuperacao")

    # Obrigatória pendente recuperavel=False NÃO cai para não-obrigatória
    avs_pend = [
        {"nota": 2.0, "peso": 1, "obrigatoria": True, "recuperavel": False},
        {"nota": 4.0, "peso": 1, "obrigatoria": False, "recuperavel": True},
        {"nota": 10.0, "peso": 4},
    ]
    r2 = avaliar_aluno(avs_pend, 10, 10, nota_recuperacao=10.0)
    assert r2["recuperacao_aplicada"] is False
    assert r2["situacao"] == "reprovado_nota"

    # Obrigatória peso 0 pode ser recuperada
    r3 = avaliar_aluno([{"nota": 2.0, "peso": 0, "obrigatoria": True}, {"nota": 8.0, "peso": 1}], 10, 10, nota_recuperacao=4.0)
    assert (r3["media_final"], r3["recuperacao_aplicada"], r3["situacao"]) == (8.0, True, "aprovado_recuperacao")

    # nota_recuperacao <= alvo não aplica recuperação
    r4 = avaliar_aluno([{"nota": 5.5, "peso": 1}, {"nota": 6.5, "peso": 1}], 10, 10, nota_recuperacao=5.5)
    assert r4["recuperacao_aplicada"] is False


def test_contrato_boletim_descarte_desempate_e_imutabilidade():
    avs = [
        {"codigo": "A0", "nota": 0.0, "peso": 0, "obrigatoria": False},
        {"codigo": "A1", "nota": 2.0, "peso": 1, "obrigatoria": True},
        {"codigo": "A2", "nota": 4.0, "peso": 1, "obrigatoria": False},
        {"codigo": "A3", "nota": 4.0, "peso": 3, "obrigatoria": False},
        {"codigo": "A4", "nota": 9.0, "peso": 2, "obrigatoria": False},
    ]
    copia = copy.deepcopy(avs)
    # Descarta A3 (menor nota elegível=4.0, maior peso=3) -> (2*1 + 4*1 + 9*2)/4 = 24/4 = 6.0
    res = avaliar_aluno(avs, 20, 20, descartar_menor=True)
    assert res["media_inicial"] == 6.0
    assert res["situacao"] == "recuperacao"
    assert avs == copia

    # Não descarta única avaliação de peso > 0
    r_unica = avaliar_aluno([{"nota": 0.0, "peso": 0}, {"nota": 7.0, "peso": 2}], 10, 10, descartar_menor=True)
    assert r_unica["media_inicial"] == 7.0


def test_contrato_boletim_validacoes_entradas_e_bool_rejeitado():
    valido = [{"nota": 7.0, "peso": 1}]
    invalidos = [
        ([], 10, 10),
        ([{"nota": 7.0, "peso": 0}], 10, 10),
        ([{"nota": -0.1, "peso": 1}], 10, 10),
        ([{"nota": 10.1, "peso": 1}], 10, 10),
        ([{"nota": True, "peso": 1}], 10, 10),
        ([{"nota": 7.0, "peso": -1}], 10, 10),
        ([{"nota": 7.0, "peso": 1, "dias_atraso": True}], 10, 10),
        ([{"nota": 7.0, "peso": 1, "penalidade_atraso_dia": -0.5}], 10, 10),
        (valido, 10, 0),
        (valido, 11, 10),
        (valido, True, 10),
    ]
    for args in invalidos:
        with pytest.raises(ValueError):
            avaliar_aluno(*args)
    with pytest.raises(ValueError):
        avaliar_aluno(valido, 8, 10, faltas_abonadas=3)
    with pytest.raises(ValueError):
        avaliar_aluno(valido, 10, 10, teto_recuperacao=10.5)
    with pytest.raises(ValueError):
        avaliar_aluno(valido, 10, 10, arredondamento="ceil")


def test_contrato_boletim_penalidade_customizada_e_piso_zero():
    avs = [
        {"nota": 4.0, "peso": 1, "obrigatoria": True, "dias_atraso": 3},
        {"nota": 1.0, "peso": 1, "dias_atraso": 5, "penalidade_atraso_dia": 0.75},
        {"nota": 10.0, "peso": 8},
    ]
    r_sem = avaliar_aluno(avs, 10, 10)
    assert (r_sem["media_inicial"], r_sem["situacao"]) == (8.3, "recuperacao")

    # Recuperação substitui sem reaplicar atraso
    r_com = avaliar_aluno(avs, 10, 10, nota_recuperacao=3.5)
    assert (r_com["media_final"], r_com["recuperacao_aplicada"], r_com["situacao"]) == (8.4, True, "aprovado_recuperacao")

    # Duas obrigatórias pendentes: substitui só uma -> continua reprovado_nota
    avs2 = [
        {"nota": 2.0, "peso": 1, "obrigatoria": True},
        {"nota": 2.5, "peso": 1, "obrigatoria": True},
        {"nota": 10.0, "peso": 8},
    ]
    r_duas = avaliar_aluno(avs2, 10, 10, nota_recuperacao=10.0)
    assert r_duas["situacao"] == "reprovado_nota"


def test_contrato_boletim_frequencia_75_exata_e_arredondada():
    r1 = avaliar_aluno([{"nota": 7.0, "peso": 1}], 15, 20)
    assert (r1["frequencia"], r1["situacao"]) == (75.0, "aprovado")

    r2 = avaliar_aluno([{"nota": 4.0, "peso": 1}], 14999, 20000, nota_recuperacao=6.0)
    assert (r2["frequencia"], r2["situacao"], r2["recuperacao_aplicada"]) == (75.0, "aprovado_recuperacao", True)

    # Reprovado por falta prevalece sobre nota 10 e bônus
    r3 = avaliar_aluno([{"nota": 10.0, "peso": 1}], 74, 100, nota_recuperacao=10.0, bonus_assiduidade=True)
    assert (r3["situacao"], r3["bonus_aplicado"], r3["recuperacao_aplicada"]) == ("reprovado_falta", False, False)



def test_contrato_leitor_descarta_linhas_sem_conteudo_e_apara_cabecalho(tmp_path):
    p = tmp_path / "cabecalho.csv"
    cabecalho = " , ".join(CABECALHO.split(","))
    p.write_text(cabecalho + "\n\n,,,,,,,,,\n", encoding="utf-8")
    assert carregar_turma(p) == []


def test_contrato_leitor_preserva_primeira_grafia_e_padroniza_vazios(tmp_path):
    p = _gravar_csv(tmp_path, "grupo.csv", [
        "João  Silva,9,10,,, Prova  Um ,8,2,,",
        " joa\u0303o silva ,9,10,0,,Prova Dois,9,1,sIm,0",
    ])
    assert carregar_turma(p) == [{
        "aluno": "João Silva", "presencas": 9, "total_aulas": 10,
        "faltas_abonadas": 0, "nota_recuperacao": None,
        "avaliacoes": [
            {"codigo": "Prova Um", "nota": 8.0, "peso": 2.0, "obrigatoria": False, "dias_atraso": 0},
            {"codigo": "Prova Dois", "nota": 9.0, "peso": 1.0, "obrigatoria": True, "dias_atraso": 0},
        ],
    }]


def test_contrato_boletim_igualdade_na_recuperacao_nao_substitui():
    resultado = avaliar_aluno([{"nota": 2, "peso": 1}, {"nota": 8, "peso": 1}],
        presencas=10, total_aulas=10, nota_recuperacao=2)
    assert resultado["media_inicial"] == resultado["media_final"] == 5.0
    assert resultado["recuperacao_aplicada"] is False
    assert resultado["situacao"] == "reprovado_nota"


def test_contrato_boletim_teto_nao_reduz_media_inicial():
    resultado = avaliar_aluno([{"nota": 6.1, "peso": 1}],
        presencas=10, total_aulas=10, nota_recuperacao=7, teto_recuperacao=5)
    assert resultado["media_final"] == 6.1
    assert resultado["situacao"] == "aprovado_recuperacao"
    assert resultado["recuperacao_aplicada"] is True


def test_contrato_fechamento_reune_resultados_prontos(monkeypatch):
    import fechamento

    registros = [
        dict(aluno="João", presencas=9, total_aulas=10, faltas_abonadas=0,
             nota_recuperacao=None, avaliacoes=[dict(codigo="J", nota=5.5, peso=1.0, obrigatoria=False, dias_atraso=0)]),
        dict(aluno="Ana", presencas=8, total_aulas=10, faltas_abonadas=0,
             nota_recuperacao=None, avaliacoes=[dict(codigo="A", nota=7.5, peso=1.0, obrigatoria=False, dias_atraso=0)]),
    ]
    def avaliar(avaliacoes, presencas, total_aulas, **opcoes):
        joao = avaliacoes[0]["codigo"] == "J"
        assert opcoes["arredondamento"] == "half_up"
        return dict(media_inicial=5.5, media_final=7.5,
                    frequencia=90.0 if joao else 80.0,
                    situacao="aprovado_recuperacao" if joao else "aprovado",
                    bonus_aplicado=not joao, recuperacao_aplicada=joao)

    monkeypatch.setattr(fechamento, "carregar_turma", lambda _: registros, raising=False)
    monkeypatch.setattr(fechamento, "avaliar_aluno", avaliar, raising=False)
    # Os imports também podem ficar locais à função de fechamento.
    monkeypatch.setattr("leitor.carregar_turma", lambda _: registros)
    monkeypatch.setattr("boletim.avaliar_aluno", avaliar)
    resultado = fechamento.fechar_turma("ignorado.csv")
    assert [registro["aluno"] for registro in resultado["alunos"]] == ["João", "Ana"]
    assert resultado["resumo"]["media_turma"] == 7.5
    assert resultado["resumo"]["taxa_aprovacao"] == 100.0
