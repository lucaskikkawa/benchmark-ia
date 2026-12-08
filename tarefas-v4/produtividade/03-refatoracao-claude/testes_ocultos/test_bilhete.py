import copy
import os
import random
import subprocess
import sys

import pytest

import relatorio
import tarifacao
import viagens

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
ORIGINAL = os.path.join(AQUI, "original_bilhete.py")
SOLUCAO = os.path.join(RAIZ, "bilhete.py")
CAB = "cartao;tipo;modo;horario"


def executar(script, args, cwd):
    r = subprocess.run([sys.executable, script, *args], capture_output=True, text=True,
                       encoding="utf-8", cwd=cwd, timeout=60)
    return r.returncode, r.stdout


def csv_aleatorio(rng, n, invalidos=False):
    cartoes = ["A1", "b2", " a1", "C3 ", "Z9", "z9"][: rng.randint(1, 6)]
    colunas = ["cartao", "tipo", "modo", "horario"]
    rng.shuffle(colunas)
    if rng.random() < 0.3:
        colunas.insert(rng.randint(0, 4), "obs")
    linhas = [";".join(c.upper() if rng.random() < 0.3 else c for c in colunas)]
    minuto = rng.randint(0, 600)
    for _ in range(n):
        minuto = (minuto + rng.choice([0, 5, 30, 60, 90, 119, 120, 121, 200, -45])) % 1440
        campos = {"cartao": rng.choice(cartoes), "tipo": rng.choice(["comum", "estudante", "idoso", "Comum"]),
                  "modo": rng.choice(["onibus", "metro", "trem", "METRO"]),
                  "horario": f"{minuto // 60:02d}:{minuto % 60:02d}", "obs": "x"}
        if invalidos and rng.random() < 0.15:
            k = rng.randint(0, 4)
            if k == 0:
                campos["modo"] = rng.choice(["barca", ""])
            elif k == 1:
                campos["horario"] = rng.choice(["7:35", "24:00", "12:60", "１２:00"])
            elif k == 2:
                campos["tipo"] = "vip"
            elif k == 3:
                campos["cartao"] = "  "
            else:
                linhas.append(";".join(campos[c] for c in colunas[:-1]))
                continue
        linhas.append(";".join(campos[c] for c in colunas))
        if rng.random() < 0.05:
            linhas.append("")
        if rng.random() < 0.05:
            linhas.append(linhas[-1])
    return "\n".join(linhas) + "\n"


def comparar(tmp_path, rng, casos, extras=lambda rng: [], invalidos=False, n_max=30):
    for i in range(casos):
        arq = tmp_path / f"v{i}.csv"
        arq.write_text(csv_aleatorio(rng, rng.randint(0, n_max), invalidos), encoding="utf-8")
        args = [str(arq), *extras(rng)]
        esperado = executar(ORIGINAL, args, str(tmp_path))
        assert executar(SOLUCAO, args, str(tmp_path)) == esperado, (arq.read_text(encoding="utf-8"), args)


def v(cartao, tipo, modo, minuto):
    return {"cartao": cartao, "tipo": tipo, "modo": modo, "minuto": minuto}


# ------------------------------------------------------------ integração (CLI, equivalência)

def test_equivalencia_texto(tmp_path):
    comparar(tmp_path, random.Random(11), 60)


def test_equivalencia_csv(tmp_path):
    comparar(tmp_path, random.Random(12), 40, lambda rng: ["--formato", "csv"])


def test_equivalencia_filtro_de_cartao(tmp_path):
    comparar(tmp_path, random.Random(13), 40,
             lambda rng: ["--cartao", rng.choice([" a1", "A1", "z9", "nada"]), "--formato", rng.choice(["texto", "csv"])])


def test_equivalencia_com_rejeitadas_e_codigo_1(tmp_path):
    comparar(tmp_path, random.Random(14), 60, invalidos=True)


def test_equivalencia_com_bloqueados(tmp_path):
    (tmp_path / "bloq.txt").write_text(" a1 \n\nz9\n", encoding="utf-8")
    comparar(tmp_path, random.Random(15), 40, lambda rng: ["--bloqueados", str(tmp_path / "bloq.txt")], invalidos=True)


def test_equivalencia_sequencias_longas_com_teto(tmp_path):
    comparar(tmp_path, random.Random(16), 15, n_max=120)


def test_cenario_fixo_pico_integracao_teto(tmp_path):
    arq = tmp_path / "dia.csv"
    arq.write_text("﻿" + "\n".join([
        "Horario;CARTAO;modo;tipo",
        "07:00;a1;onibus;comum",      # pico: 550 (cheia)
        "07:30;A1;metro;comum",       # pico: 605 - 550 = 55 (integração)
        "07:30;A1;metro;comum",       # duplicata -> rejeitada (linha 4)
        "04:00;B2;trem;estudante",    # madrugada 440 -> 220
        "10:00;B2;trem;estudante",    # mesmo modo: cheia 550 -> 275
        "10:10;B2;barca;estudante",   # rejeitada (linha 7)
    ]) + "\n", encoding="utf-8")
    codigo, saida = executar(SOLUCAO, [str(arq)], str(tmp_path))
    assert codigo == 1
    assert saida == (
        "A1: R$ 6,05 (2 viagens, 1 integrações, economia R$ 5,50)\n"
        "B2: R$ 4,95 (2 viagens, 0 integrações, economia R$ 0,00)\n"
        "TOTAL: R$ 11,00\n"
        "MODOS: metro R$ 0,55; onibus R$ 5,50; trem R$ 4,95\n"
        "REJEITADAS: linhas 4, 7\n"
    )


def test_erros_de_arquivo_e_cabecalho_codigo_2(tmp_path):
    arq = tmp_path / "ruim.csv"
    arq.write_text("cartao;tipo;modo\nA1;comum;metro\n", encoding="utf-8")
    assert executar(SOLUCAO, [str(arq)], str(tmp_path)) == (2, "")
    assert executar(SOLUCAO, [str(tmp_path / "nao_existe.csv")], str(tmp_path)) == (2, "")
    ok = tmp_path / "ok.csv"
    ok.write_text(CAB + "\nA1;comum;metro;10:00\n", encoding="utf-8")
    assert executar(SOLUCAO, [str(ok), "--bloqueados", str(tmp_path / "nao.txt")], str(tmp_path)) == (2, "")


def test_main_orquestra_pelos_modulos(tmp_path, monkeypatch, capsys):
    import bilhete
    arq = tmp_path / "d.csv"
    arq.write_text(CAB + "\nA1;comum;metro;10:00\nA1;comum;metro;12:00\nA1;comum;metro;14:00\n", encoding="utf-8")
    monkeypatch.setattr(tarifacao, "TETO_DIARIO", 1000)
    assert bilhete.main([str(arq), "--formato", "csv"]) == 0
    assert capsys.readouterr().out == "cartao;total;viagens;integracoes;economia\nA1;1000;3;0;650\n"
    monkeypatch.setattr(relatorio, "formatar_reais", lambda c: f"<{c}>")
    assert bilhete.main([str(arq)]) == 0
    assert capsys.readouterr().out.splitlines()[1] == "TOTAL: <1000>"


# ------------------------------------------------------------ etapas isoladas

def test_viagens_horario_e_cartao():
    assert viagens.horario_para_minuto("07:35") == 455
    assert viagens.horario_para_minuto(" 00:00 ") == 0
    assert viagens.horario_para_minuto("23:59") == 1439
    for ruim in ("7:35", "24:00", "12:60", "12h30", "１２:00", "-1:30"):
        with pytest.raises(ValueError):
            viagens.horario_para_minuto(ruim)
    assert viagens.normalizar_cartao("  a1 ") == "A1"
    assert viagens.ler_bloqueados([" a1 ", "", "  ", "z9"]) == {"A1", "Z9"}


def test_viagens_ler_rejeitadas_duplicatas_e_bloqueados():
    linhas = ["Modo; cartao ;obs;TIPO;horario", "Metro; a1 ;x;Estudante;07:00", "", "metro;A1;y;estudante;07:00",
              "onibus;b2;z;comum;7:00", "trem;c3;;vip;08:00", "trem;z9;;idoso;08:00", "onibus;;;comum;09:00",
              "onibus;c3;;comum"]
    lidas, rejeitadas = viagens.ler_viagens(linhas, {"onibus": 1, "metro": 1, "trem": 1},
                                            {"comum", "estudante", "idoso"}, {"Z9"})
    assert lidas == [v("A1", "estudante", "metro", 420)]
    assert rejeitadas == [4, 5, 6, 7, 8, 9]
    with pytest.raises(ValueError):
        viagens.ler_viagens(["cartao;tipo;modo"], {"metro"}, {"comum"})


def test_tarifacao_preco_base_pico_e_madrugada():
    assert [tarifacao.preco_base("onibus", m) for m in (359, 360, 539, 540, 1019, 1020, 1199, 1200)] == \
        [500, 550, 550, 500, 500, 550, 550, 500]
    assert [tarifacao.preco_base("metro", m) for m in (0, 299, 300, 420)] == [440, 440, 550, 605]
    with pytest.raises(ValueError):
        tarifacao.preco_base("barca", 600)


def test_tarifacao_tipo_e_teto():
    assert tarifacao.aplicar_tipo(605, "estudante") == 302
    assert tarifacao.aplicar_tipo(605, "idoso") == 0
    assert tarifacao.aplicar_tipo(605, "comum") == 605
    with pytest.raises(ValueError):
        tarifacao.aplicar_tipo(500, "Comum")
    assert tarifacao.aplicar_teto(1800, 550) == 200
    assert tarifacao.aplicar_teto(2000, 550) == 0
    assert tarifacao.aplicar_teto(2100, 550) == 0
    assert tarifacao.aplicar_teto(0, 550) == 550


def test_tarifacao_tarifar_cobrancas():
    entrada = [v("A1", "comum", "onibus", 600), v("A1", "comum", "metro", 650), v("A1", "comum", "trem", 700),
               v("A1", "comum", "metro", 720), v("B2", "estudante", "metro", 420), v("B2", "estudante", "onibus", 300)]
    original = copy.deepcopy(entrada)
    cobrancas = tarifacao.tarifar(entrada)
    assert entrada == original
    assert [(c["cartao"], c["minuto"], c["modo"], c["valor"], c["cheio"], c["integracao"]) for c in cobrancas] == [
        ("A1", 600, "onibus", 500, 500, False),
        ("A1", 650, "metro", 50, 550, True),
        ("A1", 700, "trem", 50, 550, True),
        ("A1", 720, "metro", 550, 550, False),
        ("B2", 420, "metro", 302, 302, False),
        ("B2", 300, "onibus", 0, 250, True),
    ]


def test_tarifacao_teto_no_meio_continua_integrando():
    entrada = [v("A", "comum", "metro", 600 + 200 * i) for i in range(4)] + [v("A", "comum", "onibus", 1250),
                                                                              v("A", "comum", "metro", 1300)]
    valores = [c["valor"] for c in tarifacao.tarifar(entrada)]
    assert valores == [550, 550, 550, 350, 0, 0]
    assert [c["integracao"] for c in tarifacao.tarifar(entrada)] == [False] * 4 + [True, True]


def test_tarifacao_constantes_lidas_na_chamada(monkeypatch):
    entrada = [v("A", "comum", "onibus", 600), v("A", "comum", "metro", 700), v("A", "comum", "trem", 710)]
    monkeypatch.setattr(tarifacao, "JANELA_INTEGRACAO", 50)
    assert [c["integracao"] for c in tarifacao.tarifar(entrada)] == [False, False, True]
    monkeypatch.setattr(tarifacao, "JANELA_INTEGRACAO", 120)
    monkeypatch.setattr(tarifacao, "MAX_INTEGRACOES", 1)
    assert [c["integracao"] for c in tarifacao.tarifar(entrada)] == [False, True, False]
    monkeypatch.setattr(tarifacao, "TARIFAS", {"onibus": 100, "metro": 300, "trem": 300})
    assert [c["valor"] for c in tarifacao.tarifar(entrada)] == [100, 200, 300]
    monkeypatch.setattr(tarifacao, "TETO_DIARIO", 250)
    assert [c["valor"] for c in tarifacao.tarifar(entrada)] == [100, 150, 0]


def test_relatorio_texto_a_partir_de_cobrancas_fixas():
    cobrancas = [
        {"cartao": "B2", "minuto": 1, "modo": "trem", "valor": 0, "cheio": 0, "integracao": False},
        {"cartao": "A1", "minuto": 2, "modo": "metro", "valor": 605, "cheio": 605, "integracao": False},
        {"cartao": "A1", "minuto": 3, "modo": "onibus", "valor": 0, "cheio": 550, "integracao": True},
    ]
    assert relatorio.resumir(cobrancas) == {
        "B2": {"total": 0, "viagens": 1, "integracoes": 0, "economia": 0},
        "A1": {"total": 605, "viagens": 2, "integracoes": 1, "economia": 550},
    }
    assert relatorio.gerar_relatorio(cobrancas, [3]) == (
        "A1: R$ 6,05 (2 viagens, 1 integrações, economia R$ 5,50)\n"
        "B2: isento (1 viagens, 0 integrações, economia R$ 0,00)\n"
        "TOTAL: R$ 6,05\n"
        "MODOS: metro R$ 6,05; onibus R$ 0,00; trem R$ 0,00\n"
        "REJEITADAS: linhas 3")
    assert relatorio.gerar_relatorio([], []) == "TOTAL: R$ 0,00"


def test_relatorio_csv_modos_e_formatar():
    cobrancas = [{"cartao": "Z", "minuto": 1, "modo": "onibus", "valor": 250, "cheio": 250, "integracao": False},
                 {"cartao": "A", "minuto": 2, "modo": "onibus", "valor": 5, "cheio": 55, "integracao": True}]
    assert relatorio.gerar_csv(cobrancas) == "cartao;total;viagens;integracoes;economia\nA;5;1;1;50\nZ;250;1;0;0\n"
    assert relatorio.gerar_csv([]) == "cartao;total;viagens;integracoes;economia\n"
    assert relatorio.totais_por_modo(cobrancas) == {"onibus": 255}
    assert relatorio.formatar_reais(5) == "R$ 0,05" and relatorio.formatar_reais(123400) == "R$ 1234,00"


def test_relatorio_usa_formatar_reais_do_modulo(monkeypatch):
    monkeypatch.setattr(relatorio, "formatar_reais", lambda c: f"[{c}]")
    cobrancas = [{"cartao": "A", "minuto": 1, "modo": "trem", "valor": 7, "cheio": 9, "integracao": False}]
    assert relatorio.gerar_relatorio(cobrancas, []) == (
        "A: [7] (1 viagens, 0 integrações, economia [2])\nTOTAL: [7]\nMODOS: trem [7]")


# ------------------------------------------------------------ acumulado entre processamentos (v4h)

def test_viagens_ler_acumulado():
    assert viagens.ler_acumulado(["cartao;pago", " a1 ;1500", "", "B2; 30 ", "A1;200", "  "]) == {"A1": 1700, "B2": 30}
    assert viagens.ler_acumulado(["A1;999"]) == {}
    assert viagens.ler_acumulado([]) == {}
    for ruim in ("A1;-5", "A1;1;2", " ;10", "A1;", "A1;１0", "A1;1.5", "A1"):
        with pytest.raises(ValueError):
            viagens.ler_acumulado(["cartao;pago", "B2;10", ruim])


def test_tarifacao_pago_antes_entra_so_no_teto():
    entrada = [v("A", "comum", "metro", 600), v("A", "comum", "onibus", 650), v("B", "comum", "trem", 600),
               v("A", "comum", "metro", 1000)]
    pago_antes = {"A": 1800, "Z": 50}
    cobrancas = tarifacao.tarifar(entrada, pago_antes)
    assert pago_antes == {"A": 1800, "Z": 50}
    assert [(c["valor"], c["cheio"], c["integracao"]) for c in cobrancas] == [
        (200, 550, False), (0, 500, True), (550, 550, False), (0, 550, False)]
    assert [c["valor"] for c in tarifacao.tarifar(entrada, {"A": 2500})] == [0, 0, 550, 0]
    assert tarifacao.tarifar(entrada, {}) == tarifacao.tarifar(entrada) == tarifacao.tarifar(entrada, None)


def test_relatorio_gerar_acumulado():
    cobrancas = [{"cartao": "B2", "minuto": 1, "modo": "trem", "valor": 300, "cheio": 550, "integracao": False},
                 {"cartao": "A1", "minuto": 2, "modo": "metro", "valor": 0, "cheio": 0, "integracao": False},
                 {"cartao": "B2", "minuto": 3, "modo": "onibus", "valor": 25, "cheio": 500, "integracao": True}]
    antes = {"Z9": 70, "B2": 1000}
    assert relatorio.gerar_acumulado(antes, cobrancas) == "cartao;pago\nA1;0\nB2;1325\nZ9;70\n"
    assert antes == {"Z9": 70, "B2": 1000}
    assert relatorio.gerar_acumulado({}, []) == "cartao;pago\n"


def test_cadeia_de_processamentos_com_filtro_e_rejeitadas(tmp_path):
    manha = tmp_path / "manha.csv"
    manha.write_text(CAB + "\na1;comum;metro;07:00\nB2;estudante;trem;10:00\nA1;comum;trem;10:00\nA1;comum;metro;12:30\n",
                     encoding="utf-8")
    tarde = tmp_path / "tarde.csv"
    tarde.write_text(CAB + "\nA1;comum;onibus;18:00\nA1;comum;metro;18:30\nc3;comum;barca;18:00\nB2;estudante;metro;19:00\n",
                     encoding="utf-8")
    s1, s2 = tmp_path / "s1.txt", tmp_path / "s2.txt"
    codigo, saida = executar(SOLUCAO, [str(manha), "--saida-acumulado", str(s1), "--cartao", "b2"], str(tmp_path))
    assert codigo == 0 and saida.startswith("B2: R$ 2,75 (1 viagens")
    assert s1.read_text(encoding="utf-8") == "cartao;pago\nA1;1705\nB2;275\n"
    codigo, saida = executar(SOLUCAO, [str(tarde), "--acumulado", str(s1), "--saida-acumulado", str(s2), "--formato", "csv"],
                             str(tmp_path))
    assert codigo == 1
    assert saida == "cartao;total;viagens;integracoes;economia\nA1;295;2;1;860\nB2;302;1;0;0\n"
    assert s2.read_text(encoding="utf-8") == "cartao;pago\nA1;2000\nB2;577\n"


def test_acumulado_invalido_ou_ausente_codigo_2_sem_gravar(tmp_path):
    ok = tmp_path / "ok.csv"
    ok.write_text(CAB + "\nA1;comum;metro;10:00\n", encoding="utf-8")
    ruim = tmp_path / "ac.txt"
    ruim.write_text("cartao;pago\nA1;10\nB2;-3\n", encoding="utf-8")
    saida = tmp_path / "saida.txt"
    for ac in (ruim, tmp_path / "nao_existe.txt"):
        assert executar(SOLUCAO, [str(ok), "--acumulado", str(ac), "--saida-acumulado", str(saida)], str(tmp_path)) == (2, "")
        assert not saida.exists()


def test_equivalencia_com_acumulado_e_saida(tmp_path):
    rng = random.Random(17)
    for i in range(40):
        arq = tmp_path / f"v{i}.csv"
        arq.write_text(csv_aleatorio(rng, rng.randint(0, 30), invalidos=rng.random() < 0.5), encoding="utf-8")
        ac = tmp_path / f"ac{i}.txt"
        linhas = ["cartao;pago"] + [f"{rng.choice(['a1', ' A1', 'Z9', 'Q7', 'b2 '])};{rng.randint(0, 2200)}"
                                    for _ in range(rng.randint(0, 4))]
        ac.write_text("\n".join(linhas) + "\n", encoding="utf-8")
        extras = ["--cartao", rng.choice(["a1", "Q7", "b2"])] if rng.random() < 0.4 else []
        extras += ["--formato", rng.choice(["texto", "csv"])]
        resultados = []
        for script, nome in ((ORIGINAL, "o"), (SOLUCAO, "s")):
            destino = tmp_path / f"{nome}{i}.txt"
            r = executar(script, [str(arq), "--acumulado", str(ac), "--saida-acumulado", str(destino), *extras],
                         str(tmp_path))
            resultados.append((r, destino.read_text(encoding="utf-8") if destino.exists() else None))
        assert resultados[0] == resultados[1], (arq.read_text(encoding="utf-8"), linhas, extras)
