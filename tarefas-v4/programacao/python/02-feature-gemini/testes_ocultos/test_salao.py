from decimal import Decimal, ROUND_HALF_EVEN, ROUND_HALF_UP
import os
import random
import subprocess
import sys
import unicodedata
import pytest

from fila import FilaEspera
from layout import LayoutSalao, normalizar_area, normalizar_texto
import metricas
from metricas import calcular_relatorio
from salao import GerenciadorSalao


# ============================================================================
# SEÇÃO 1: TESTES POR ETAPA (14 testes — 50%)
# Cada módulo testado isoladamente com entradas fixas definidas no próprio teste
# ============================================================================


# --- Etapa 1: layout.py (5 testes) ---


def test_etapa_layout_normalizacao_nfc_e_contrato_area_buscar_melhor():
    assert normalizar_texto("  Mesa\t A\u03011 ") == "Mesa Á1"
    assert unicodedata.is_normalized("NFC", normalizar_texto("Jose\u0301   Silva"))
    assert normalizar_area("  A\u0301REA\t VIP ") == "área vip"

    for ruim in ("", "   ", 123, None):
        with pytest.raises(ValueError):
            normalizar_texto(ruim)
        with pytest.raises(ValueError):
            normalizar_area(ruim)

    layout = LayoutSalao()
    layout.adicionar_mesa("  Mesa   A\u03011 ", 4, area="  A\u0301rea   VIP ")
    with pytest.raises(ValueError):
        layout.adicionar_mesa("Mesa Á1", 4, area="área vip")

    # Contrato de junção: buscar_melhor exige área previamente normalizada
    assert layout.buscar_melhor(4, area="área vip") == ["Mesa Á1"]
    assert layout.buscar_melhor(4, area="inexistente") is None
    for area_nao_norm in ("Área VIP", " área vip ", "a\u0301rea vip", "", "   ", 10):
        with pytest.raises(ValueError):
            layout.buscar_melhor(2, area=area_nao_norm)


def test_etapa_layout_combinacoes_5_chaves_e_max_desperdicio():
    layout = LayoutSalao(max_desperdicio=1)
    layout.adicionar_mesa("GRANDE", 8, combinavel=False, area="salao")
    layout.adicionar_mesa("A1", 4, area="beta")
    layout.adicionar_mesa("Z9", 4, area="alpha")

    # Desempate por área lexicográfica vence ID menor (alpha/Z9 antes de beta/A1)
    assert layout.buscar_melhor(4) == ["Z9"]
    layout.ocupar_mesas(["Z9"], "G1", 4)
    assert layout.buscar_melhor(4) == ["A1"]
    layout.ocupar_mesas(["A1"], "G2", 4)

    # max_desperdicio=1 desqualifica GRANDE (8) para 5 pessoas; seleciona par (3+3=6)
    layout.adicionar_mesa("P1", 3, combinavel=True, area="salao")
    layout.adicionar_mesa("P2", 3, combinavel=True, area="salao")
    layout.adicionar_mesa("NC", 3, combinavel=False, area="salao")
    layout.conectar_mesas("P1", "NC")
    assert layout.buscar_melhor(5, area="salao") is None
    layout.conectar_mesas("P1", "P2")
    assert layout.buscar_melhor(5, area="salao") == ["P1", "P2"]
    layout.ocupar_mesas(["P1", "P2"], "G3", 5)

    # Trincas: triângulo (T4,T5,T6 com 3 arestas) vence caminho (T1,T2,T3 com 2 arestas)
    for mid in ("T1", "T2", "T3", "T4", "T5", "T6"):
        layout.adicionar_mesa(mid, 2, combinavel=True, area="salao")
    for u, v in [("T1", "T2"), ("T2", "T3"), ("T4", "T5"), ("T5", "T6"), ("T6", "T4")]:
        layout.conectar_mesas(u, v)

    assert layout.buscar_melhor(5, area="salao") == ["T4", "T5", "T6"]
    layout.ocupar_mesas(["T4", "T5", "T6"], "Tri", 5)
    assert layout.buscar_melhor(5, area="salao") == ["T1", "T2", "T3"]


def test_etapa_layout_lotes_ocupar_conectar_e_liberar_precedencia():
    layout = LayoutSalao(max_desperdicio=1)
    layout.adicionar_mesa("A", 4, combinavel=True, area="salao")
    layout.adicionar_mesa("B", 4, combinavel=True, area="salao")
    layout.adicionar_mesa("C", 2, combinavel=True, area="varanda")

    # Precedência em conectar_mesas: ValueError (vazia) > KeyError (inexistente) > ValueError (auto/área)
    with pytest.raises(ValueError):
        layout.conectar_mesas("   ", "NAO_EXISTE")
    with pytest.raises(KeyError):
        layout.conectar_mesas("NAO_EXISTE", "NAO_EXISTE")
    with pytest.raises(ValueError):
        layout.conectar_mesas("A", "A")
    with pytest.raises(ValueError):
        layout.conectar_mesas("A", "C")
    layout.conectar_mesas("A", "B")
    layout.conectar_mesas("B", "A")  # idempotente

    # Precedência em ocupar_mesas: formato/duplicata -> KeyError -> áreas/ocupada
    with pytest.raises(ValueError):
        layout.ocupar_mesas(["A", "A"], "Ana", 4)
    with pytest.raises(KeyError):
        layout.ocupar_mesas(["A", "Z99"], "Ana", 4)
    with pytest.raises(ValueError):
        layout.ocupar_mesas(["A", "C"], "Ana", 4)
    assert all(not m["ocupada"] for m in layout.status_mesas().values())

    # alocar_lote atômico: falha no 3º pedido desfaz os 2 primeiros
    assert layout.alocar_lote([
        {"cliente": "G1", "pessoas": 4},
        {"cliente": "G2", "pessoas": 4},
        {"cliente": "G3", "pessoas": 3},
    ]) is None
    assert all(not m["ocupada"] for m in layout.status_mesas().values())

    # alocar_lote bem-sucedido + liberar_mesa precedência e modo idempotente
    assert layout.alocar_lote([{"cliente": "Ana", "pessoas": 7}, {"cliente": "Ana", "pessoas": 2}]) == [["A", "B"], ["C"]]
    assert layout.liberar_mesa("B") == ["A", "B"]
    assert layout.status_mesas()["C"]["ocupada"] is True
    with pytest.raises(ValueError):
        layout.liberar_mesa("A")
    assert layout.liberar_mesa("A", idempotente=True) == []
    with pytest.raises(ValueError):
        layout.liberar_mesa("NAO_EXISTE", idempotente="sim")
    with pytest.raises(KeyError):
        layout.liberar_mesa("NAO_EXISTE", idempotente=True)


def test_etapa_layout_snapshot_formato_intermediario_e_copias_defensivas():
    layout = LayoutSalao()
    layout.adicionar_mesa("M2", 4, combinavel=True, area="  Varanda  ")
    layout.adicionar_mesa("M1", 4, combinavel=True, area="VARANDA")
    layout.conectar_mesas("M1", "M2")
    layout.ocupar_mesas(["M2", "M1"], "  Jose\u0301  ", 6)

    snap = layout.exportar_snapshot()
    assert set(snap.keys()) == {"mesas", "alocacoes"}
    assert snap["mesas"]["M1"] == {
        "capacidade": 4,
        "combinavel": True,
        "area": "varanda",
        "ocupada": True,
        "cliente": "José",
    }
    assert snap["alocacoes"] == [
        {"mesas": ["M1", "M2"], "area": "varanda", "pessoas": 6, "cliente": "José"}
    ]

    # Mutar snapshot e status_mesas não pode corromper estado interno
    snap["mesas"]["M1"]["ocupada"] = False
    snap["alocacoes"][0]["mesas"].append("M99")
    st = layout.status_mesas()
    st["M2"]["cliente"] = "MUTADO"

    snap2 = layout.exportar_snapshot()
    assert snap2["mesas"]["M1"]["ocupada"] is True
    assert snap2["mesas"]["M2"]["cliente"] == "José"
    assert snap2["alocacoes"][0]["mesas"] == ["M1", "M2"]


def test_etapa_layout_transferir_alocacao_reuso_rollback_e_capacidade_ocupar():
    layout = LayoutSalao(max_desperdicio=1)
    for mid, cap in (("M1", 2), ("M2", 2), ("M3", 2)):
        layout.adicionar_mesa(mid, cap, combinavel=True, area="salao")
    layout.adicionar_mesa("S4", 4, combinavel=False, area="salao")
    layout.adicionar_mesa("V1", 4, combinavel=False, area="  Varanda ")
    layout.conectar_mesas("M1", "M2")
    layout.conectar_mesas("M2", "M3")

    # ocupar_mesas valida capacidade total >= pessoas, após existência (KeyError)
    with pytest.raises(KeyError):
        layout.ocupar_mesas(["INEXISTENTE"], "Ana", 99)
    with pytest.raises(ValueError):
        layout.ocupar_mesas(["M1"], "Ana", 3)
    assert layout.status_mesas()["M1"]["ocupada"] is False

    # Ocupa duas alocações para a mesma cliente Ana
    assert layout.ocupar_mesas(["M1", "M2"], "Ana", 4) == ["M1", "M2"]
    assert layout.ocupar_mesas(["S4"], "Ana", 4) == ["S4"]

    # Expansão reutilizando as próprias mesas da alocação (["M1", "M2"] -> ["M1", "M2", "M3"])
    assert layout.transferir_alocacao("M2", nova_area="SALAO", novas_pessoas=6) == ["M1", "M2", "M3"]
    snap = layout.exportar_snapshot()
    assert {"mesas": ["M1", "M2", "M3"], "area": "salao", "pessoas": 6, "cliente": "Ana"} in snap["alocacoes"]

    # Rollback atômico quando destino não comporta (sem afetar a outra alocação de Ana)
    assert layout.transferir_alocacao("M1", nova_area="varanda", novas_pessoas=6) is None
    snap_rb = layout.exportar_snapshot()
    assert {"mesas": ["M1", "M2", "M3"], "area": "salao", "pessoas": 6, "cliente": "Ana"} in snap_rb["alocacoes"]
    assert {"mesas": ["S4"], "area": "salao", "pessoas": 4, "cliente": "Ana"} in snap_rb["alocacoes"]

    # Transferência bem-sucedida para outra área com redução de pessoas
    assert layout.transferir_alocacao("M3", nova_area="  VARANDA ", novas_pessoas=3) == ["V1"]
    st = layout.status_mesas()
    assert not st["M1"]["ocupada"] and not st["M2"]["ocupada"] and not st["M3"]["ocupada"]
    assert st["V1"]["ocupada"] is True and st["V1"]["cliente"] == "Ana" and st["S4"]["ocupada"] is True

    # Precedência de erros em transferir_alocacao: ValueError args -> KeyError -> ValueError livre
    with pytest.raises(ValueError):
        layout.transferir_alocacao("INEXISTENTE", novas_pessoas=True)
    with pytest.raises(KeyError):
        layout.transferir_alocacao("INEXISTENTE", novas_pessoas=2)
    with pytest.raises(ValueError):
        layout.transferir_alocacao("M1", novas_pessoas=2)


# --- Etapa 2: fila.py (5 testes) ---


def test_etapa_fila_prioridade_anti_starvation_e_fallback():
    fila = FilaEspera(max_preferenciais_consecutivos=2)
    n1 = fila.entrar("N1", 2, preferencial=False)
    n2 = fila.entrar("N2", 6, preferencial=False)
    p1 = fila.entrar("P1", 2, preferencial=True)
    p2 = fila.entrar("P2", 2, preferencial=True)
    p3 = fila.entrar("P3", 2, preferencial=True)
    p4 = fila.entrar("P4", 2, preferencial=True)

    buscador_ate_4 = lambda pessoas, area: ["M1"] if pessoas <= 4 else None
    assert fila.selecionar_proximo(buscador_ate_4)["ticket_id"] == p1
    assert fila.selecionar_proximo(buscador_ate_4)["ticket_id"] == p2
    # Atingiu 2 preferenciais -> anti-starvation chama N1 e zera contador
    assert fila.selecionar_proximo(buscador_ate_4)["ticket_id"] == n1
    assert fila.selecionar_proximo(buscador_ate_4)["ticket_id"] == p3
    # Próximo ainda < 2 preferenciais -> chama P4
    assert fila.selecionar_proximo(buscador_ate_4)["ticket_id"] == p4
    # Agora só resta N2 (6 pessoas), mas buscador só atende <= 4 -> None sem alterar fila
    assert fila.selecionar_proximo(buscador_ate_4) is None

    # Fallback: preferenciais_consecutivos == 2, N2 inelegível, novo P5 elegível -> chama P5
    p5 = fila.entrar("P5", 2, preferencial=True)
    assert fila.selecionar_proximo(buscador_ate_4)["ticket_id"] == p5
    assert [x["ticket_id"] for x in fila.listar()] == [n2]


def test_etapa_fila_pulos_promocao_desistencia_e_copias():
    fila = FilaEspera(max_preferenciais_consecutivos=2, max_pulos_promocao=2)
    n1 = fila.entrar("N1", 6, preferencial=False, area="varanda")
    p1 = fila.entrar("P1", 6, preferencial=True, area="varanda")
    s1 = fila.entrar("S1", 2, preferencial=False, area="salao")
    s2 = fila.entrar("S2", 2, preferencial=False, area="salao")

    so_salao = lambda pessoas, area: ["S1"] if area == "salao" else None
    assert fila.selecionar_proximo(so_salao)["ticket_id"] == s1
    assert fila.listar()[0]["pulos"] == 1 and fila.listar()[0]["preferencial"] is False

    assert fila.selecionar_proximo(so_salao)["ticket_id"] == s2
    estado = fila.listar()
    # N1 chegou a 2 pulos -> promovido a preferencial!
    assert estado[0]["ticket_id"] == n1 and estado[0]["pulos"] == 2 and estado[0]["preferencial"] is True
    assert estado[1]["ticket_id"] == p1 and estado[1]["pulos"] == 2

    # Cópias defensivas em listar()
    estado[0]["cliente"] = "MUTADO"
    assert fila.listar()[0]["cliente"] == "N1"

    # Desistência e KeyError em ticket inexistente
    fila.desistir(p1)
    assert [x["ticket_id"] for x in fila.listar()] == [n1]
    with pytest.raises(KeyError):
        fila.desistir(p1)


def test_etapa_fila_idempotencia_nfc_e_validacoes():
    for bad in (
        dict(max_preferenciais_consecutivos=0),
        dict(max_preferenciais_consecutivos=True),
        dict(max_pulos_promocao=0),
        dict(max_pulos_promocao=False),
    ):
        with pytest.raises(ValueError):
            FilaEspera(**bad)

    fila = FilaEspera()
    t1 = fila.entrar("  Jose\u0301   Silva ", 2, preferencial=True, area="SALÃO", chave_idempotencia="  ch-e\u0301 ")
    t1_dup = fila.entrar("josé silva", 2, preferencial=True, area="  sala\u0303o ", chave_idempotencia="ch-é")
    assert t1_dup == t1 and len(fila.listar()) == 1

    # Após desistência, mesma chave + mesmo payload retorna mesmo ticket_id sem reinserir
    fila.desistir(t1)
    assert fila.entrar("José Silva", 2, preferencial=True, area="salão", chave_idempotencia="ch-é") == t1
    assert fila.listar() == []

    # Payload divergente -> ValueError
    with pytest.raises(ValueError):
        fila.entrar("José Silva", 3, preferencial=True, area="salão", chave_idempotencia="ch-é")

    # Chave é case-sensitive e falha de validação não consome chave
    with pytest.raises(ValueError):
        fila.entrar("Ana", 0, chave_idempotencia="CH-É")
    t2 = fila.entrar("Ana", 2, chave_idempotencia="CH-É")
    assert t2 != t1


def test_etapa_fila_juncao_cache_buscador_e_propagacao_erro():
    fila = FilaEspera(max_preferenciais_consecutivos=2, max_pulos_promocao=1)
    for i in range(5):
        fila.entrar(f"G{i}", 8, preferencial=False, area="  A\u0301rea VIP ")
    t_alvo = fila.entrar("Alvo", 2, preferencial=False, area="  Salão ")

    chamadas: list[tuple[int, str | None]] = []

    def spy_buscador(pessoas: int, area: str | None) -> list[str] | None:
        chamadas.append((pessoas, area))
        return ["M2", "M1"] if pessoas == 2 else None

    res = fila.selecionar_proximo(spy_buscador)
    assert res["ticket_id"] == t_alvo and res["mesas"] == ["M1", "M2"]
    # Contrato de junção: área passada normalizada e cache por (pessoas, area) -> apenas 2 chamadas!
    assert chamadas == [(8, "área vip"), (2, "salão")]

    # Contrato de junção: retorno inválido ou exceção no buscador não muta fila
    snapshot_antes = fila.listar()
    with pytest.raises(ValueError):
        fila.selecionar_proximo(lambda p, a: [])
    assert fila.listar() == snapshot_antes

    def buscador_falha(p: int, a: str | None):
        raise RuntimeError("falha simulada")

    with pytest.raises(RuntimeError):
        fila.selecionar_proximo(buscador_falha)
    assert fila.listar() == snapshot_antes


def test_etapa_fila_exportar_restaurar_estado_e_validacao():
    fila = FilaEspera(max_preferenciais_consecutivos=2, max_pulos_promocao=1)
    t_c1 = fila.entrar("Comum1", 6, preferencial=False, area="varanda", chave_idempotencia="k-c1")
    t_p1 = fila.entrar("Pref1", 2, preferencial=True, area="salao", chave_idempotencia="k-p1")
    t_p2 = fila.entrar("Pref2", 2, preferencial=True, area="salao")

    # Chama P1: preferenciais_consecutivos vira 1 e Comum1 é promovido (pulos=1)
    assert fila.selecionar_proximo(lambda p, a: ["S1"] if p == 2 else None)["ticket_id"] == t_p1
    estado_salvo = fila.exportar_estado()
    assert estado_salvo["preferenciais_consecutivos"] == 1
    assert estado_salvo["seq"] == 3

    # Mutar o dicionário exportado não pode afetar a fila
    estado_salvo["fila"][0]["cliente"] = "CORROMPIDO"
    estado_salvo["idempotencia"]["k-c1"]["pessoas"] = 999
    assert fila.listar()[0]["cliente"] == "Comum1"
    estado_limpo = fila.exportar_estado()

    # Avança estado da fila (consome P2, desiste C1, entra novo)
    assert fila.selecionar_proximo(lambda p, a: ["S2"] if p == 2 else None)["ticket_id"] == t_p2
    fila.desistir(t_c1)
    fila.entrar("Novo", 2)

    # Restaura estado salvo e verifica restauração completa (fila, contador, seq e idempotência)
    fila.restaurar_estado(estado_limpo)
    assert [x["ticket_id"] for x in fila.listar()] == [t_c1, t_p2]
    assert fila.listar()[0]["preferencial"] is True and fila.listar()[0]["pulos"] == 1
    assert fila.entrar("comum1", 6, preferencial=False, area="VARANDA", chave_idempotencia="k-c1") == t_c1
    t_novo = fila.entrar("Comum2", 2, preferencial=False, area="salao")
    assert t_novo == "T0004"

    # Validação rigorosa de restaurar_estado sem mutar estado atual em caso de erro
    antes = fila.exportar_estado()
    invalidos = [
        "nao_dict",
        {"seq": True, "preferenciais_consecutivos": 0, "fila": [], "pendentes": [], "idempotencia": {}},
        {"seq": 1, "preferenciais_consecutivos": 0, "fila": [{"ordem": 2, "ticket_id": "T1", "cliente": "A", "pessoas": 2, "preferencial": False, "area": None, "pulos": 0}], "pendentes": [], "idempotencia": {}},
        {"seq": 5, "preferenciais_consecutivos": 0, "fila": [
            {"ordem": 2, "ticket_id": "T1", "cliente": "A", "pessoas": 2, "preferencial": False, "area": None, "pulos": 0},
            {"ordem": 2, "ticket_id": "T2", "cliente": "B", "pessoas": 2, "preferencial": False, "area": None, "pulos": 0},
        ], "pendentes": [], "idempotencia": {}},
        {"seq": 5, "preferenciais_consecutivos": 0, "fila": [
            {"ordem": 1, "ticket_id": "T1", "cliente": "A", "pessoas": 2, "preferencial": False, "area": "Salao", "pulos": 0},
        ], "pendentes": [], "idempotencia": {}},
        {"seq": 5, "preferenciais_consecutivos": 0, "fila": [], "pendentes": [], "idempotencia": {" k ": {"cliente_cf": "a", "pessoas": 2, "preferencial": False, "area": None, "ticket_id": "T1"}}},
        {"seq": 5, "preferenciais_consecutivos": 0, "fila": [], "pendentes": [], "idempotencia": {"k": {"cliente_cf": "MAIUSCULO", "pessoas": 2, "preferencial": False, "area": None, "ticket_id": "T1"}}},
        {"seq": 5, "preferenciais_consecutivos": 0, "fila": [], "pendentes": [], "idempotencia": {"k": {"cliente_cf": "a", "pessoas": True, "preferencial": False, "area": None, "ticket_id": "T1"}}},
    ]
    for ruim in invalidos:
        with pytest.raises(ValueError):
            fila.restaurar_estado(ruim)
    assert fila.exportar_estado() == antes


# --- Etapa 3: metricas.py (4 testes) ---


def test_etapa_metricas_decimal_half_up_vs_half_even_e_vazio():
    assert calcular_relatorio({"mesas": {}, "alocacoes": []}) == {
        "total_mesas": 0,
        "mesas_ocupadas": 0,
        "capacidade_total": 0,
        "capacidade_ocupada": 0,
        "pessoas_alocadas": 0,
        "taxa_ocupacao_assentos": 0.0,
        "eficiencia_alocacao": 0.0,
        "por_area": {},
    }

    # Snapshot fixo: 17/32 = 53.125% (HALF_UP -> 53.13; HALF_EVEN -> 53.12)
    snap = {
        "mesas": {
            "S1": {"capacidade": 8, "combinavel": True, "area": "salão", "ocupada": True, "cliente": "A"},
            "S2": {"capacidade": 8, "combinavel": True, "area": "salão", "ocupada": True, "cliente": "B"},
            "S3": {"capacidade": 8, "combinavel": True, "area": "salão", "ocupada": True, "cliente": "C"},
            "S4": {"capacidade": 8, "combinavel": True, "area": "salão", "ocupada": True, "cliente": "D"},
            "V1": {"capacidade": 10, "combinavel": True, "area": "varanda", "ocupada": True, "cliente": "E"},
            "V2": {"capacidade": 7, "combinavel": True, "area": "varanda", "ocupada": True, "cliente": "E"},
            "V3": {"capacidade": 8, "combinavel": False, "area": "varanda", "ocupada": False, "cliente": None},
            "V4": {"capacidade": 7, "combinavel": False, "area": "varanda", "ocupada": False, "cliente": None},
        },
        "alocacoes": [
            {"mesas": ["S1"], "area": "salão", "pessoas": 5, "cliente": "A"},
            {"mesas": ["S2"], "area": "salão", "pessoas": 5, "cliente": "B"},
            {"mesas": ["S3"], "area": "salão", "pessoas": 4, "cliente": "C"},
            {"mesas": ["S4"], "area": "salão", "pessoas": 3, "cliente": "D"},
            {"mesas": ["V1", "V2"], "area": "varanda", "pessoas": 12, "cliente": "E"},
        ],
    }
    rel = calcular_relatorio(snap)
    assert rel["por_area"]["salão"]["eficiencia_alocacao"] == 53.12  # 17/32 * 100 -> HALF_EVEN
    assert rel["por_area"]["varanda"]["taxa_ocupacao_assentos"] == 53.13  # 17/32 * 100 -> HALF_UP
    assert rel["por_area"]["varanda"]["pessoas_alocadas"] == 12  # não duplica em mesa combinada

    # 19/32 = 59.375% -> HALF_EVEN arredonda para par (59.38)
    snap["alocacoes"][3]["pessoas"] = 5
    assert calcular_relatorio(snap)["por_area"]["salão"]["eficiencia_alocacao"] == 59.38


def test_etapa_metricas_por_area_ordenacao_e_agregacao_global():
    snap = {
        "mesas": {
            "Z1": {"capacidade": 4, "combinavel": False, "area": "zoológico", "ocupada": False, "cliente": None},
            "A1": {"capacidade": 6, "combinavel": False, "area": "alpha", "ocupada": True, "cliente": "Ana"},
            "M1": {"capacidade": 4, "combinavel": False, "area": "meio", "ocupada": True, "cliente": "Bia"},
        },
        "alocacoes": [
            {"mesas": ["A1"], "area": "alpha", "pessoas": 5, "cliente": "Ana"},
            {"mesas": ["M1"], "area": "meio", "pessoas": 4, "cliente": "Bia"},
        ],
    }
    rel = calcular_relatorio(snap)
    assert list(rel["por_area"].keys()) == ["alpha", "meio", "zoológico"]
    assert rel["por_area"]["zoológico"]["taxa_ocupacao_assentos"] == 0.0
    assert rel["por_area"]["zoológico"]["eficiencia_alocacao"] == 0.0
    assert rel["total_mesas"] == 3 and rel["mesas_ocupadas"] == 2
    assert rel["capacidade_total"] == 14 and rel["capacidade_ocupada"] == 10 and rel["pessoas_alocadas"] == 9
    assert rel["taxa_ocupacao_assentos"] == 71.43
    assert rel["eficiencia_alocacao"] == 90.0


def test_etapa_metricas_validacao_contrato_snapshot():
    invalidos = [
        "nao_dict",
        {"mesas": []},
        # Área não normalizada (caixa alta e NFD)
        {"mesas": {"M1": {"capacidade": 4, "area": "Salao", "ocupada": False}}, "alocacoes": []},
        {"mesas": {"M1": {"capacidade": 4, "area": "sala\u0303o", "ocupada": False}}, "alocacoes": []},
        # Mesa ocupada sem alocação correspondente
        {"mesas": {"M1": {"capacidade": 4, "area": "salao", "ocupada": True}}, "alocacoes": []},
        # Alocação referenciando mesa livre
        {
            "mesas": {"M1": {"capacidade": 4, "area": "salao", "ocupada": False}},
            "alocacoes": [{"mesas": ["M1"], "area": "salao", "pessoas": 2}],
        },
        # Alocação com área divergente da mesa
        {
            "mesas": {"M1": {"capacidade": 4, "area": "salao", "ocupada": True}},
            "alocacoes": [{"mesas": ["M1"], "area": "varanda", "pessoas": 2}],
        },
        # Mesa duplicada em duas alocações
        {
            "mesas": {"M1": {"capacidade": 4, "area": "salao", "ocupada": True}},
            "alocacoes": [
                {"mesas": ["M1"], "area": "salao", "pessoas": 2},
                {"mesas": ["M1"], "area": "salao", "pessoas": 2},
            ],
        },
        # pessoas bool/inválido
        {
            "mesas": {"M1": {"capacidade": 4, "area": "salao", "ocupada": True}},
            "alocacoes": [{"mesas": ["M1"], "area": "salao", "pessoas": True}],
        },
    ]
    for snap_ruim in invalidos:
        with pytest.raises(ValueError):
            calcular_relatorio(snap_ruim)


def test_etapa_metricas_contrato_ordenacao_capacidade_e_diagnostico():
    # calcular_relatorio rejeita mesas fora de ordem e pessoas > capacidade total da alocação
    snap_desordenado = {
        "mesas": {
            "M1": {"capacidade": 4, "area": "salao", "ocupada": True},
            "M2": {"capacidade": 4, "area": "salao", "ocupada": True},
        },
        "alocacoes": [{"mesas": ["M2", "M1"], "area": "salao", "pessoas": 6}],
    }
    snap_superlotado = {
        "mesas": {
            "M1": {"capacidade": 4, "area": "salao", "ocupada": True},
            "M2": {"capacidade": 4, "area": "salao", "ocupada": True},
        },
        "alocacoes": [{"mesas": ["M1", "M2"], "area": "salao", "pessoas": 9}],
    }
    for ruim in (snap_desordenado, snap_superlotado):
        with pytest.raises(ValueError):
            calcular_relatorio(ruim)

    # diagnosticar_salao com snapshot e fila fixos (inclui área só na fila, área só no layout, sem_area e desempate)
    snap = {
        "mesas": {
            "A1": {"capacidade": 4, "area": "alpha", "ocupada": False},
            "B1": {"capacidade": 4, "area": "beta", "ocupada": True},
            "D1": {"capacidade": 4, "area": "delta", "ocupada": False},
            "Z1": {"capacidade": 2, "area": "zeta", "ocupada": True},
        },
        "alocacoes": [
            {"mesas": ["B1"], "area": "beta", "pessoas": 4},
            {"mesas": ["Z1"], "area": "zeta", "pessoas": 2},
        ],
    }
    fila_fixa = [
        {"ticket_id": "T1", "cliente": "C1", "pessoas": 4, "preferencial": True, "area": "alpha", "pulos": 0},
        {"ticket_id": "T2", "cliente": "C2", "pessoas": 2, "preferencial": False, "area": "alpha", "pulos": 1},
        {"ticket_id": "T3", "cliente": "C3", "pessoas": 6, "preferencial": True, "area": "beta", "pulos": 0},
        {"ticket_id": "T4", "cliente": "C4", "pessoas": 3, "preferencial": False, "area": "gamma", "pulos": 0},
        {"ticket_id": "T5", "cliente": "C5", "pessoas": 3, "preferencial": False, "area": "gamma", "pulos": 0},
        {"ticket_id": "T6", "cliente": "C6", "pessoas": 6, "preferencial": False, "area": "zeta", "pulos": 0},
        {"ticket_id": "T7", "cliente": "C7", "pessoas": 3, "preferencial": True, "area": None, "pulos": 0},
        {"ticket_id": "T8", "cliente": "C8", "pessoas": 2, "preferencial": False, "area": None, "pulos": 2},
    ]
    diag = metricas.diagnosticar_salao(snap, fila_fixa)
    assert diag["fila_total"] == 8 and diag["fila_preferenciais"] == 3 and diag["pessoas_aguardando"] == 29
    assert diag["sem_area"] == {"tickets": 2, "pessoas": 5}
    assert list(diag["por_area_fila"].keys()) == ["alpha", "beta", "delta", "gamma", "zeta"]
    assert diag["por_area_fila"]["gamma"] == {"tickets": 2, "pessoas": 6, "assentos_livres": 0, "deficit_assentos": 6}
    assert diag["por_area_fila"]["alpha"] == {"tickets": 2, "pessoas": 6, "assentos_livres": 4, "deficit_assentos": 2}
    assert diag["por_area_fila"]["delta"] == {"tickets": 0, "pessoas": 0, "assentos_livres": 4, "deficit_assentos": 0}
    # Ranking: gamma (def=6,pes=6,t=2) > beta (def=6,pes=6,t=1,area='beta') > zeta (def=6,pes=6,t=1,area='zeta') > alpha (def=2); delta fora (tickets=0)
    assert diag["ranking_pressao"] == ["gamma", "beta", "zeta", "alpha"]

    # Validação de fila em diagnosticar_salao
    filas_ruins = [
        "nao_lista",
        [{"ticket_id": "T1", "pessoas": 2, "preferencial": False, "area": "Alpha", "pulos": 0}],
        [
            {"ticket_id": "T1", "pessoas": 2, "preferencial": False, "area": None, "pulos": 0},
            {"ticket_id": "T1", "pessoas": 2, "preferencial": False, "area": None, "pulos": 0},
        ],
        [{"ticket_id": "T1", "pessoas": 2, "preferencial": False, "area": None, "pulos": -1}],
        [{"ticket_id": "T1", "pessoas": 2, "preferencial": False, "area": None, "pulos": True}],
        [{"ticket_id": "T1", "pessoas": True, "preferencial": False, "area": None, "pulos": 0}],
    ]
    for fr in filas_ruins:
        with pytest.raises(ValueError):
            metricas.diagnosticar_salao(snap, fr)


# ============================================================================
# SEÇÃO 2: TESTES DE INTEGRAÇÃO (14 testes — 50%)
# Fluxo completo via GerenciadorSalao (salao.py) cobrindo todas as camadas
# ============================================================================


def test_integracao_fluxo_legado_compativel_e_desempate_mesa_unica():
    s = GerenciadorSalao()
    s.adicionar_mesa("M2", 4)
    s.adicionar_mesa("M1", 4)
    s.adicionar_mesa("M3", 6)
    assert s.alocar_grupo("Ana", 3) == ["M1"]
    assert s.alocar_grupo("Bia", 4) == ["M2"]
    assert s.status_mesas()["M1"] == {
        "capacidade": 4,
        "combinavel": False,
        "area": "salao",
        "ocupada": True,
        "cliente": "Ana",
    }
    assert s.liberar_mesa("M1") == ["M1"]
    assert s.status_mesas()["M1"]["ocupada"] is False


def test_integracao_combinacao_ate_3_mesas_desempate_e_desperdicio():
    s = GerenciadorSalao(max_desperdicio=1)
    s.adicionar_mesa("M_BIG", 8, combinavel=False, area="salao")
    for mid in ("T1", "T2", "T3", "T4", "T5", "T6"):
        s.adicionar_mesa(mid, 2, combinavel=True, area="salao")
    for u, v in [("T1", "T2"), ("T2", "T3"), ("T4", "T5"), ("T5", "T6"), ("T6", "T4")]:
        s.conectar_mesas(u, v)

    # 5 pessoas: M_BIG excede max_desperdicio=1; triângulo T4-T5-T6 vence caminho T1-T2-T3
    assert s.alocar_grupo("Tri", 5) == ["T4", "T5", "T6"]
    assert s.alocar_grupo("Cam", 6) == ["T1", "T2", "T3"]
    assert s.alocar_grupo("Big", 7) == ["M_BIG"]
    assert s.alocar_grupo("Extra", 2) is None


def test_integracao_normalizacao_nfc_ponta_a_ponta():
    s = GerenciadorSalao()
    s.adicionar_mesa("  Mesa\t A\u03011 ", 4, combinavel=True, area="  A\u0301rea   VIP ")
    s.adicionar_mesa("Mesa Á2", 4, combinavel=True, area="área vip")
    s.conectar_mesas("Mesa Á1", "  Mesa   A\u03012 ")

    t1 = s.entrar_fila("  Jose\u0301   da   Silva ", 8, area="  ÁREA\t VIP ")
    chamado = s.chamar_proximo()
    assert chamado["ticket_id"] == t1
    assert chamado["cliente"] == "José da Silva"
    assert chamado["area"] == "área vip"
    assert chamado["mesas"] == ["Mesa Á1", "Mesa Á2"]

    rel = s.relatorio_ocupacao()
    assert list(rel["por_area"].keys()) == ["área vip"]
    assert rel["por_area"]["área vip"]["pessoas_alocadas"] == 8
    assert s.liberar_mesa("  Mesa   A\u03011 ") == ["Mesa Á1", "Mesa Á2"]


def test_integracao_alocar_lote_atomico_e_metricas_em_rollback():
    s = GerenciadorSalao(max_desperdicio=1)
    s.adicionar_mesa("M1", 4, combinavel=True)
    s.adicionar_mesa("M2", 4, combinavel=True)
    s.adicionar_mesa("M3", 2, combinavel=False)
    s.conectar_mesas("M1", "M2")

    assert s.alocar_lote([
        {"cliente": "G1", "pessoas": 4},
        {"cliente": "G2", "pessoas": 4},
        {"cliente": "G3", "pessoas": 3},
    ]) is None
    assert all(not m["ocupada"] for m in s.status_mesas().values())
    assert s.relatorio_ocupacao()["pessoas_alocadas"] == 0
    assert s.relatorio_ocupacao()["mesas_ocupadas"] == 0

    assert s.alocar_lote([
        {"cliente": "  Ana  ", "pessoas": 7},
        {"cliente": "Bia", "pessoas": 2},
    ]) == [["M1", "M2"], ["M3"]]
    rel = s.relatorio_ocupacao()
    assert rel["mesas_ocupadas"] == 3 and rel["pessoas_alocadas"] == 9 and rel["eficiencia_alocacao"] == 90.0


def test_integracao_liberar_combinada_idempotente_mesmo_cliente():
    s = GerenciadorSalao()
    for mid in ("A", "B", "C"):
        s.adicionar_mesa(mid, 2, combinavel=True)
    s.adicionar_mesa("D", 2)
    s.conectar_mesas("A", "B")
    s.conectar_mesas("B", "C")

    assert s.alocar_grupo("Ana", 6) == ["A", "B", "C"]
    assert s.alocar_grupo("Ana", 2) == ["D"]
    assert s.liberar_mesa("B") == ["A", "B", "C"]
    assert s.liberar_mesa("B", idempotente=True) == []

    st = s.status_mesas()
    assert not st["A"]["ocupada"] and not st["C"]["ocupada"]
    assert st["D"]["ocupada"] is True and st["D"]["cliente"] == "Ana"
    rel = s.relatorio_ocupacao()
    assert rel["mesas_ocupadas"] == 1 and rel["pessoas_alocadas"] == 2


def test_integracao_fila_pula_grupo_grande_e_aloca_trinca_ao_liberar():
    s = GerenciadorSalao()
    for mid in ("M1", "M2", "M3"):
        s.adicionar_mesa(mid, 3, combinavel=True)
    s.conectar_mesas("M1", "M2")
    s.conectar_mesas("M2", "M3")
    s.alocar_grupo("Ocupante", 2)

    t_grande = s.entrar_fila("Grande8", 8, preferencial=True)
    t_pequeno = s.entrar_fila("Pequeno3", 3, preferencial=False)

    c1 = s.chamar_proximo()
    assert c1["ticket_id"] == t_pequeno and c1["mesas"] == ["M2"]
    assert s.chamar_proximo() is None

    s.liberar_mesa("M1")
    s.liberar_mesa("M2")
    c2 = s.chamar_proximo()
    assert c2["ticket_id"] == t_grande and c2["mesas"] == ["M1", "M2", "M3"] and c2["pulos"] == 1
    assert s.relatorio_ocupacao()["pessoas_alocadas"] == 8


def test_integracao_promocao_por_pulos_areas_e_anti_starvation():
    s = GerenciadorSalao(max_preferenciais_consecutivos=2, max_pulos_promocao=2)
    s.adicionar_mesa("S1", 2, area="salao")
    s.adicionar_mesa("S2", 2, area="salao")
    s.adicionar_mesa("V1", 6, area="varanda")
    s.adicionar_mesa("V2", 6, area="varanda")
    s.alocar_grupo("Bloco1", 6, area="varanda")
    s.alocar_grupo("Bloco2", 6, area="varanda")

    n1 = s.entrar_fila("N1", 6, preferencial=False, area="varanda")
    p1 = s.entrar_fila("P1", 6, preferencial=True, area="varanda")
    sa = s.entrar_fila("SA", 2, preferencial=False, area="salao")
    sb = s.entrar_fila("SB", 2, preferencial=False, area="salao")

    assert s.chamar_proximo()["ticket_id"] == sa
    assert s.chamar_proximo()["ticket_id"] == sb
    assert s.listar_fila()[0]["ticket_id"] == n1 and s.listar_fila()[0]["preferencial"] is True

    p2 = s.entrar_fila("P2", 6, preferencial=True, area="varanda")
    n2 = s.entrar_fila("N2", 6, preferencial=False, area="varanda")
    s.liberar_mesa("V1")
    s.liberar_mesa("V2")

    assert s.chamar_proximo()["ticket_id"] == n1
    assert s.chamar_proximo()["ticket_id"] == p1
    s.liberar_mesa("V1")
    # Após 2 preferenciais consecutivos (n1 promovido e p1), chama comum n2
    c3 = s.chamar_proximo()
    assert c3["ticket_id"] == n2 and c3["preferencial"] is False
    assert s.listar_fila()[0]["ticket_id"] == p2 and s.listar_fila()[0]["pulos"] == 1


def test_integracao_idempotencia_fila_apos_promocao_e_chamada():
    s = GerenciadorSalao(max_preferenciais_consecutivos=1, max_desperdicio=2, max_pulos_promocao=1)
    for mid, cap, area in [("A1", 2, "Área Norte"), ("A2", 2, "área norte"), ("A3", 2, "Área Norte"), ("B1", 4, "Área Sul")]:
        s.adicionar_mesa(mid, cap, combinavel=True, area=area)
    s.conectar_mesas("A1", "A2")
    s.conectar_mesas("A2", "A3")
    s.conectar_mesas("A3", "A1")

    assert s.alocar_grupo("Lote", 5, area="A\u0301REA NORTE") == ["A1", "A2", "A3"]
    tn = s.entrar_fila("Norte", 6, preferencial=False, area="área norte", chave_idempotencia="k-norte")
    ts = s.entrar_fila("Sul", 3, preferencial=False, area="área sul", chave_idempotencia="k-sul")
    assert s.chamar_proximo()["ticket_id"] == ts
    assert s.listar_fila()[0]["preferencial"] is True

    # Reenvio idempotente com payload original (preferencial=False) retorna tn sem erro
    assert s.entrar_fila("norte", 6, preferencial=False, area="ÁREA NORTE", chave_idempotencia="k-norte") == tn
    s.liberar_mesa("A2")
    assert s.chamar_proximo()["ticket_id"] == tn
    assert s.entrar_fila("Norte", 6, preferencial=False, area="área norte", chave_idempotencia="k-norte") == tn
    assert s.listar_fila() == []
    with pytest.raises(ValueError):
        s.entrar_fila("Norte", 5, preferencial=False, area="área norte", chave_idempotencia="k-norte")


def test_integracao_relatorio_decimal_apos_alocacoes_e_liberacoes():
    s = GerenciadorSalao()
    for mid in ("S1", "S2", "S3", "S4"):
        s.adicionar_mesa(mid, 8, combinavel=True, area="Salão")
    s.adicionar_mesa("V1", 10, combinavel=True, area="Varanda")
    s.adicionar_mesa("V2", 7, combinavel=True, area="Varanda")
    s.adicionar_mesa("V3", 8, area="Varanda")
    s.adicionar_mesa("V4", 7, area="Varanda")
    s.conectar_mesas("V1", "V2")

    for cli, pes in [("A", 5), ("B", 5), ("C", 4), ("D", 3)]:
        s.alocar_grupo(cli, pes, area="salão")
    s.alocar_grupo("E", 12, area="varanda")

    rel = s.relatorio_ocupacao()
    assert list(rel["por_area"].keys()) == ["salão", "varanda"]
    assert rel["por_area"]["salão"]["eficiencia_alocacao"] == 53.12  # ROUND_HALF_EVEN
    assert rel["por_area"]["varanda"]["taxa_ocupacao_assentos"] == 53.13  # ROUND_HALF_UP
    assert rel["por_area"]["varanda"]["eficiencia_alocacao"] == 70.59

    s.liberar_mesa("S4")
    s.alocar_grupo("D2", 5, area="salão")
    assert s.relatorio_ocupacao()["por_area"]["salão"]["eficiencia_alocacao"] == 59.38


def test_integracao_invariantes_sequencia_aleatoria_com_seed_e_oraculo():
    rng = random.Random(20260402)
    max_pref, max_desp, max_pulos = 2, 2, 2
    s = GerenciadorSalao(
        max_preferenciais_consecutivos=max_pref,
        max_desperdicio=max_desp,
        max_pulos_promocao=max_pulos,
    )

    mesas_spec = [
        ("A1", 2, True, "salao"), ("A2", 2, True, "salao"), ("A3", 3, True, "salao"),
        ("A4", 4, True, "salao"), ("A5", 6, False, "salao"), ("B1", 2, True, "varanda"),
        ("B2", 3, True, "varanda"), ("B3", 3, True, "varanda"), ("B4", 4, False, "varanda"),
    ]
    arestas = [("A1", "A2"), ("A2", "A3"), ("A3", "A4"), ("A2", "A4"), ("B1", "B2"), ("B2", "B3")]
    for mid, cap, comb, area in mesas_spec:
        s.adicionar_mesa(mid, cap, combinavel=comb, area=area)
    for u, v in arestas:
        s.conectar_mesas(u, v)

    o_mesas = {mid: {"cap": cap, "comb": comb, "area": area, "occ": False, "grp": None, "pes": 0} for mid, cap, comb, area in mesas_spec}
    o_adj: dict[str, set[str]] = {mid: set() for mid, *_ in mesas_spec}
    for u, v in arestas:
        o_adj[u].add(v)
        o_adj[v].add(u)
    o_fila: list[dict] = []
    o_pref_seq = o_ordem = 0

    def o_arestas(t: tuple[str, ...]) -> int:
        if len(t) == 1:
            return 0
        if len(t) == 2:
            return int(t[1] in o_adj[t[0]])
        return int(t[1] in o_adj[t[0]]) + int(t[2] in o_adj[t[0]]) + int(t[2] in o_adj[t[1]])

    def o_buscar(pessoas: int, area: str | None) -> list[str] | None:
        ids = sorted(m for m, d in o_mesas.items() if not d["occ"] and (area is None or d["area"] == area))
        for k in (1, 2, 3):
            if k == 1:
                subs = [(x,) for x in ids]
            elif k == 2:
                subs = [(ids[i], ids[j]) for i in range(len(ids)) for j in range(i + 1, len(ids))]
            else:
                subs = [(ids[i], ids[j], ids[l]) for i in range(len(ids)) for j in range(i + 1, len(ids)) for l in range(j + 1, len(ids))]
            cands = []
            for sub in subs:
                if len({o_mesas[x]["area"] for x in sub}) != 1:
                    continue
                if k > 1 and not all(o_mesas[x]["comb"] for x in sub):
                    continue
                ar = o_arestas(sub)
                if (k == 2 and ar < 1) or (k == 3 and ar < 2):
                    continue
                cap = sum(o_mesas[x]["cap"] for x in sub)
                if pessoas <= cap <= pessoas + max_desp:
                    cands.append((cap, o_mesas[sub[0]]["area"], -ar, sub))
            if cands:
                cands.sort()
                return list(cands[0][3])
        return None

    for step in range(160):
        op = rng.choices(["entrar", "chamar", "alocar", "liberar", "desistir"], weights=[30, 30, 15, 20, 5])[0]
        if op == "entrar":
            p = rng.randint(1, 8)
            pref = rng.choice([False, False, True])
            area = rng.choice([None, "salao", "varanda", "  VARANDA "])
            area_n = None if area is None else " ".join(area.split()).casefold()
            tid = s.entrar_fila(f"C{step}", p, preferencial=pref, area=area)
            o_ordem += 1
            o_fila.append({"ordem": o_ordem, "tid": tid, "p": p, "pref": pref, "area": area_n, "pulos": 0})
        elif op == "alocar":
            p = rng.randint(1, 8)
            area = rng.choice([None, "salao", "varanda"])
            esp = o_buscar(p, area)
            assert s.alocar_grupo(f"D{step}", p, area=area) == esp
            if esp:
                for idx_m, m in enumerate(esp):
                    o_mesas[m]["occ"], o_mesas[m]["grp"], o_mesas[m]["pes"] = True, tuple(esp), (p if idx_m == 0 else 0)
        elif op == "liberar":
            ocupadas = [m for m, d in o_mesas.items() if d["occ"]]
            if ocupadas:
                m = rng.choice(ocupadas)
                grp = sorted(o_mesas[m]["grp"])
                for x in grp:
                    o_mesas[x]["occ"], o_mesas[x]["grp"], o_mesas[x]["pes"] = False, None, 0
                assert s.liberar_mesa(m) == grp
        elif op == "desistir" and o_fila:
            tid = o_fila.pop(rng.randrange(len(o_fila)))["tid"]
            s.desistir_fila(tid)
        elif op == "chamar":
            flags = (False, True) if o_pref_seq >= max_pref else (True, False)
            esp = None
            for fl in flags:
                for i, item in enumerate(o_fila):
                    if item["pref"] != fl:
                        continue
                    esc = o_buscar(item["p"], item["area"])
                    if esc is not None:
                        it = o_fila.pop(i)
                        for idx_m, m in enumerate(esc):
                            o_mesas[m]["occ"], o_mesas[m]["grp"], o_mesas[m]["pes"] = True, tuple(esc), (it["p"] if idx_m == 0 else 0)
                        o_pref_seq = o_pref_seq + 1 if it["pref"] else 0
                        for rem in o_fila:
                            if rem["ordem"] < it["ordem"]:
                                rem["pulos"] += 1
                                if not rem["pref"] and rem["pulos"] >= max_pulos:
                                    rem["pref"] = True
                        esp = (it["tid"], esc, it["pref"], it["pulos"])
                        break
                if esp is not None:
                    break
            res = s.chamar_proximo()
            if esp is None:
                assert res is None
            else:
                assert (res["ticket_id"], res["mesas"], res["preferencial"], res["pulos"]) == esp

    assert [(x["ticket_id"], x["preferencial"], x["pulos"]) for x in s.listar_fila()] == [(x["tid"], x["pref"], x["pulos"]) for x in o_fila]
    rel = s.relatorio_ocupacao()
    cap_tot = sum(d["cap"] for d in o_mesas.values())
    cap_occ = sum(d["cap"] for d in o_mesas.values() if d["occ"])
    pes_occ = sum(d["pes"] for d in o_mesas.values())
    assert rel["capacidade_total"] == cap_tot and rel["capacidade_ocupada"] == cap_occ and rel["pessoas_alocadas"] == pes_occ
    assert rel["taxa_ocupacao_assentos"] == float((Decimal(cap_occ * 100) / Decimal(cap_tot)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    esp_efic = 0.0 if cap_occ == 0 else float((Decimal(pes_occ * 100) / Decimal(cap_occ)).quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN))
    assert rel["eficiencia_alocacao"] == esp_efic


def test_integracao_complexidade_grafo_grande_e_fila_em_subprocesso():
    script = """
import time
from salao import GerenciadorSalao

t0 = time.perf_counter()
s = GerenciadorSalao(max_preferenciais_consecutivos=2, max_desperdicio=1)
for g in range(48):
    ids = [f"G{g:02d}_M{k}" for k in range(5)]
    for mid in ids:
        s.adicionar_mesa(mid, 2, combinavel=True, area="salao")
    for u, v in [(ids[0], ids[1]), (ids[1], ids[2]), (ids[2], ids[3]), (ids[3], ids[4]), (ids[0], ids[2])]:
        s.conectar_mesas(u, v)

for i in range(250):
    s.entrar_fila(f"Grande{i}", 9, preferencial=(i % 3 == 0), area="salao")
for i in range(48):
    s.entrar_fila(f"Alvo{i}", 6, preferencial=(i % 2 == 0), area="salao")

for _ in range(48):
    res = s.chamar_proximo()
    assert res is not None and len(res["mesas"]) == 3
assert s.chamar_proximo() is None
print(f"{time.perf_counter() - t0:.4f}")
"""
    env = dict(os.environ)
    env["PYTHONPATH"] = os.getcwd()
    proc = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=20.0, env=env, check=False)
    assert proc.returncode == 0, f"Subprocesso falhou: {proc.stderr}"
    elapsed = float(proc.stdout.strip())
    assert elapsed < 8.0, f"Tempo excessivo ({elapsed:.3f}s): provável enumeração O(N^3) ou falta de cache na fila"


def test_integracao_chamar_lote_atomico_rollback_fila_promocoes_e_contador():
    s = GerenciadorSalao(max_preferenciais_consecutivos=2, max_pulos_promocao=1)
    s.adicionar_mesa("S1", 2, area="salao")
    s.adicionar_mesa("S2", 2, area="salao")
    s.adicionar_mesa("S3", 2, area="salao")
    s.adicionar_mesa("S4", 2, area="salao")

    # Consome 1 preferencial antes do lote para deixar contador de preferenciais consecutivos = 1
    t_p0 = s.entrar_fila("P0", 2, preferencial=True, area="salao")
    assert s.chamar_proximo()["ticket_id"] == t_p0

    # Monta fila: C_grande (inelegível -> sofreria pulo e promoção durante o lote), P1, C1, P_grande (inelegível)
    t_cg = s.entrar_fila("C_Grande", 6, preferencial=False, area="salao")
    t_p1 = s.entrar_fila("P1", 2, preferencial=True, area="salao")
    t_c1 = s.entrar_fila("C1", 2, preferencial=False, area="salao")
    t_pg = s.entrar_fila("P_Grande", 6, preferencial=True, area="salao")

    # Validação de parâmetros de chamar_lote
    for lim, at in [(0, False), (True, False), (2, "sim")]:
        with pytest.raises(ValueError):
            s.chamar_lote(lim, atomico=at)

    # Lote atômico de 3 só consegue chamar 2 (P1 e C1) -> deve reverter TUDO (mesas, fila, promoção de C_Grande e contador=1)
    assert s.chamar_lote(3, atomico=True) is None
    st = s.status_mesas()
    assert st["S1"]["ocupada"] is True and not st["S2"]["ocupada"] and not st["S3"]["ocupada"] and not st["S4"]["ocupada"]
    fila_pos = s.listar_fila()
    assert [x["ticket_id"] for x in fila_pos] == [t_cg, t_p1, t_c1, t_pg]
    assert fila_pos[0]["pulos"] == 0 and fila_pos[0]["preferencial"] is False

    # Prova que o contador de preferenciais consecutivos continuou = 1 (não zerou pelo C1 do lote revertido):
    # adiciona P2 elegível; após chamar P1 (contador -> 2), o próximo deve ser o comum C1 (anti-starvation), não P2!
    t_p2 = s.entrar_fila("P2", 2, preferencial=True, area="salao")
    assert s.chamar_proximo()["ticket_id"] == t_p1
    assert s.chamar_proximo()["ticket_id"] == t_c1

    # Lote não atômico chama apenas os elegíveis disponíveis (P2)
    parcial = s.chamar_lote(3, atomico=False)
    assert [x["ticket_id"] for x in parcial] == [t_p2]


def test_integracao_transferir_alocacao_com_fila_e_diagnostico():
    s = GerenciadorSalao(max_desperdicio=1)
    s.adicionar_mesa("V1", 2, combinavel=True, area="Varanda")
    s.adicionar_mesa("V2", 2, combinavel=True, area="Varanda")
    s.conectar_mesas("V1", "V2")
    s.adicionar_mesa("S1", 4, area="Salão")
    s.adicionar_mesa("S2", 6, area="Salão")

    assert s.alocar_grupo("Ana", 4, area="varanda") == ["V1", "V2"]
    t_v = s.entrar_fila("EsperaVaranda", 4, preferencial=False, area="  VARANDA ")
    t_s = s.entrar_fila("EsperaSalao", 6, preferencial=True, area="sala\u0303o")

    # Tentativa de transferir Ana para salão com 2 pessoas falha por max_desperdicio=1 -> rollback
    assert s.transferir_alocacao("V1", nova_area="salão", novas_pessoas=2) is None
    assert s.status_mesas()["V1"]["ocupada"] is True and s.status_mesas()["V2"]["ocupada"] is True

    # Transfere Ana para salão com 4 pessoas (libera V1+V2, ocupa S1)
    assert s.transferir_alocacao("V2", nova_area="  SALA\u0303O ", novas_pessoas=4) == ["S1"]
    diag_antes = s.diagnostico()
    assert diag_antes["por_area_fila"]["varanda"] == {"tickets": 1, "pessoas": 4, "assentos_livres": 4, "deficit_assentos": 0}
    assert diag_antes["por_area_fila"]["salão"] == {"tickets": 1, "pessoas": 6, "assentos_livres": 6, "deficit_assentos": 0}

    # Agora ambos os tickets da fila podem ser chamados em lote atômico!
    chamados = s.chamar_lote(2, atomico=True)
    assert [c["ticket_id"] for c in chamados] == [t_s, t_v]
    assert chamados[0]["mesas"] == ["S2"] and chamados[1]["mesas"] == ["V1", "V2"]
    diag_depois = s.diagnostico()
    assert diag_depois["fila_total"] == 0 and diag_depois["ranking_pressao"] == []
    assert diag_depois["ocupacao"]["pessoas_alocadas"] == 14 and diag_depois["ocupacao"]["eficiencia_alocacao"] == 100.0


def test_integracao_pipeline_completo_lotes_transferencia_e_diagnostico_pressao():
    s = GerenciadorSalao(max_preferenciais_consecutivos=2, max_desperdicio=1, max_pulos_promocao=2)
    for mid in ("A1", "A2", "A3"):
        s.adicionar_mesa(mid, 2, combinavel=True, area="  A\u0301rea Norte ")
    s.conectar_mesas("A1", "A2")
    s.conectar_mesas("A2", "A3")
    s.adicionar_mesa("B1", 4, area="Área Sul")

    assert s.alocar_lote([{"cliente": "  Jose\u0301 ", "pessoas": 4, "area": "área norte"}]) == [["A1", "A2"]]
    # Expande José in-place para 6 pessoas reutilizando A1+A2 e anexando A3
    assert s.transferir_alocacao("A2", nova_area="área norte", novas_pessoas=6) == ["A1", "A2", "A3"]

    t1 = s.entrar_fila("N1", 4, preferencial=True, area="área norte", chave_idempotencia="k1")
    assert s.entrar_fila("n1", 4, preferencial=True, area="A\u0301REA NORTE", chave_idempotencia="k1") == t1
    s.entrar_fila("S1", 4, preferencial=False, area="área sul")
    s.entrar_fila("S2", 4, preferencial=False, area="área sul")
    s.entrar_fila("X1", 5, preferencial=True, area="terraço")
    s.entrar_fila("Livre", 2, preferencial=False, area=None)

    # S1 é atendido em B1 via chamar_lote(1, atomico=True)
    lote = s.chamar_lote(1, atomico=True)
    assert len(lote) == 1 and lote[0]["mesas"] == ["B1"]

    diag = s.diagnostico()
    assert diag["fila_total"] == 4 and diag["fila_preferenciais"] == 2 and diag["pessoas_aguardando"] == 15
    assert diag["sem_area"] == {"tickets": 1, "pessoas": 2}
    # terraço: def=5, pes=5, t=1; área norte: def=4, pes=4, t=1; área sul: def=4, pes=4, t=1 (desempate alfabético)
    assert diag["ranking_pressao"] == ["terraço", "área norte", "área sul"]
    assert diag["ocupacao"]["pessoas_alocadas"] == 10 and diag["ocupacao"]["taxa_ocupacao_assentos"] == 100.0


# ============================================================================
# SEÇÃO 3: TESTES ADICIONAIS POR ETAPA E INTEGRAÇÃO (6 testes — 3 etapa + 3 integração)
# ============================================================================


def test_etapa_layout_mesclar_alocacoes_e_transferir_qualquer_area():
    layout = LayoutSalao(max_desperdicio=1)
    for mid, cap, comb, area in [
        ("M1", 2, True, "salao"), ("M2", 2, True, "salao"), ("M3", 2, True, "salao"),
        ("M4", 2, True, "salao"), ("NC", 2, False, "salao"), ("A1", 4, False, "alpha"),
    ]:
        layout.adicionar_mesa(mid, cap, combinavel=comb, area=area)
    layout.conectar_mesas("M1", "M2")
    layout.conectar_mesas("M2", "M3")
    layout.conectar_mesas("M1", "NC")

    # Precedência em mesclar_alocacoes: ValueError texto -> KeyError inexistente -> ValueError livre/mesma alocação
    with pytest.raises(ValueError):
        layout.mesclar_alocacoes("   ", "NAO_EXISTE")
    with pytest.raises(ValueError):
        layout.mesclar_alocacoes("M1", "M2", cliente_final="  ")
    with pytest.raises(KeyError):
        layout.mesclar_alocacoes("M1", "NAO_EXISTE")

    layout.ocupar_mesas(["M1"], "Ana", 2)
    layout.ocupar_mesas(["M2"], "Bia", 2)
    layout.ocupar_mesas(["M3"], "Cid", 1)
    layout.ocupar_mesas(["M4"], "Dan", 2)
    layout.ocupar_mesas(["NC"], "Eva", 2)
    layout.ocupar_mesas(["A1"], "Fio", 4)

    # Rejeita mesma alocação, áreas distintas, desconexas, não combinável e excesso de desperdício sem mutar
    for args in [("M1", "M1"), ("M1", "A1"), ("M1", "M4"), ("M1", "NC")]:
        with pytest.raises(ValueError):
            layout.mesclar_alocacoes(*args)
    assert len(layout.exportar_snapshot()["alocacoes"]) == 6

    # Mescla M1 (2) + M2 (2) mantendo cliente de mesa_a ("Ana")
    assert layout.mesclar_alocacoes("M1", "M2") == ["M1", "M2"]
    assert layout.status_mesas()["M2"]["cliente"] == "Ana"

    # Mescla [M1, M2] (4 pessoas, cap 4) + M3 (1 pessoa, cap 2) -> cap 6, pessoas 5 (desp 1 <= max_desp=1), com cliente_final NFC
    assert layout.mesclar_alocacoes("M2", "M3", cliente_final="  Jose\u0301   Unido ") == ["M1", "M2", "M3"]
    snap = layout.exportar_snapshot()
    assert {"mesas": ["M1", "M2", "M3"], "area": "salao", "pessoas": 5, "cliente": "José Unido"} in snap["alocacoes"]
    assert all(layout.status_mesas()[m]["cliente"] == "José Unido" for m in ("M1", "M2", "M3"))

    # Tentativa de mesclar > 3 mesas falha atomicamente
    layout.conectar_mesas("M3", "M4")
    with pytest.raises(ValueError):
        layout.mesclar_alocacoes("M1", "M4")
    assert layout.liberar_mesa("M2") == ["M1", "M2", "M3"]

    # transferir_alocacao com nova_area=None busca em QUALQUER área (alpha vence salao pelo desempate)
    layout.liberar_mesa("A1")
    layout.ocupar_mesas(["M1", "M2"], "Ana", 4)
    assert layout.transferir_alocacao("M1", nova_area=None, novas_pessoas=4) == ["A1"]


def test_etapa_fila_convocacao_2_fases_reinsercao_ordem_e_curto_circuito():
    fila = FilaEspera(max_preferenciais_consecutivos=2, max_pulos_promocao=2)
    t_c1 = fila.entrar("Comum1", 6, preferencial=False, area="varanda")
    t_p1 = fila.entrar("Pref1", 2, preferencial=True, area="salao")
    t_c2 = fila.entrar("Comum2", 2, preferencial=False, area="salao")

    # Curto-circuito: como Pref1 é elegível, buscador não deve ser chamado para os comuns (6, varanda) ou (2, salao) extra!
    chamadas: list[tuple[int, str | None]] = []

    def spy(p: int, a: str | None):
        chamadas.append((p, a))
        return ["S2", "S1"] if p == 2 else None

    conv = fila.convocar_proximo(spy)
    assert chamadas == [(2, "salao")]
    assert conv["ticket_id"] == t_p1 and conv["mesas"] == ["S1", "S2"]
    assert [x["ticket_id"] for x in fila.listar_pendentes()] == [t_p1]
    assert fila.listar()[0]["pulos"] == 1  # Comum1 (ordem 1 < ordem 2) ganhou 1 pulo

    # desistir não encontra ticket que está em pendentes
    with pytest.raises(KeyError):
        fila.desistir(t_p1)
    with pytest.raises(ValueError):
        fila.confirmar_convocacao("   ")
    with pytest.raises(ValueError):
        fila.cancelar_convocacao(t_p1, reinserir="sim")

    # Exportar/restaurar preserva pendentes e rejeita colisão de ordem/ticket_id ou mesas fora de ordem
    estado = fila.exportar_estado()
    assert len(estado["pendentes"]) == 1 and estado["pendentes"][0]["mesas"] == ["S1", "S2"]
    for ruim in [
        {**estado, "pendentes": [{**estado["pendentes"][0], "mesas": ["S2", "S1"]}]},
        {**estado, "pendentes": [{**estado["pendentes"][0], "ticket_id": t_c1}]},
        {**estado, "pendentes": [{**estado["pendentes"][0], "ordem": 1}]},
    ]:
        with pytest.raises(ValueError):
            fila.restaurar_estado(ruim)

    # Novo ticket entra com ordem 4; cancelar t_p1 com reinserir=True o devolve à ordem 2 (ANTES de t_c2 e t_p2!)
    t_p2 = fila.entrar("Pref2", 2, preferencial=True, area="salao")
    canc = fila.cancelar_convocacao(t_p1, reinserir=True)
    assert canc["ticket_id"] == t_p1 and fila.listar_pendentes() == []
    assert [x["ticket_id"] for x in fila.listar()] == [t_c1, t_p1, t_c2, t_p2]

    # Confirmação bem-sucedida remove de pendentes; repetir dá KeyError
    conv2 = fila.convocar_proximo(lambda p, a: ["S1"] if p == 2 else None)
    assert conv2["ticket_id"] == t_p1
    assert fila.confirmar_convocacao(t_p1)["ticket_id"] == t_p1
    assert fila.listar_pendentes() == []
    with pytest.raises(KeyError):
        fila.confirmar_convocacao(t_p1)


def test_etapa_metricas_diagnostico_conciliacao_pendentes():
    snap = {
        "mesas": {
            "A1": {"capacidade": 4, "area": "alpha", "ocupada": True},
            "A2": {"capacidade": 2, "area": "alpha", "ocupada": True},
            "B1": {"capacidade": 4, "area": "beta", "ocupada": False},
        },
        "alocacoes": [
            {"mesas": ["A1", "A2"], "area": "alpha", "pessoas": 5},
        ],
    }
    fila = [{"ticket_id": "T1", "cliente": "C1", "pessoas": 3, "preferencial": False, "area": "beta", "pulos": 0}]

    # pendentes=None mantém zeros
    d0 = metricas.diagnosticar_salao(snap, fila)
    assert d0["pendentes_total"] == 0 and d0["pessoas_pendentes"] == 0

    # Pendente conciliado 1-para-1 com a alocação ["A1", "A2"]
    pend_ok = [{"ticket_id": "T2", "cliente": "C2", "pessoas": 5, "preferencial": True, "area": "alpha", "pulos": 1, "mesas": ["A1", "A2"]}]
    d1 = metricas.diagnosticar_salao(snap, fila, pendentes=pend_ok)
    assert d1["pendentes_total"] == 1 and d1["pessoas_pendentes"] == 5

    # Pendente com area=None também concilia com alocação de qualquer área
    pend_sem_area = [{**pend_ok[0], "area": None}]
    assert metricas.diagnosticar_salao(snap, fila, pendentes=pend_sem_area)["pendentes_total"] == 1

    # Divergências rejeitadas com ValueError
    pendentes_ruins = [
        "nao_lista",
        [{**pend_ok[0], "ticket_id": "T1"}],  # colide com fila
        [{**pend_ok[0], "mesas": ["A2", "A1"]}],  # fora de ordem
        [{**pend_ok[0], "mesas": ["A1"]}],  # não corresponde à alocação completa
        [{**pend_ok[0], "pessoas": 4}],  # pessoas diverge da alocação
        [{**pend_ok[0], "area": "beta"}],  # área diverge da alocação
        [pend_ok[0], {**pend_ok[0], "ticket_id": "T3"}],  # dois pendentes na mesma alocação
    ]
    for ruim in pendentes_ruins:
        with pytest.raises(ValueError):
            metricas.diagnosticar_salao(snap, fila, pendentes=ruim)


def test_integracao_convocacao_confirmacao_cancelamento_e_diagnostico():
    s = GerenciadorSalao(max_preferenciais_consecutivos=2, max_pulos_promocao=2)
    s.adicionar_mesa("S1", 2, combinavel=True, area="Salão")
    s.adicionar_mesa("S2", 2, combinavel=True, area="Salão")
    s.conectar_mesas("S1", "S2")

    t1 = s.entrar_fila("Primeiro", 4, preferencial=True, area="salão")
    t2 = s.entrar_fila("Segundo", 4, preferencial=True, area="salão")

    conv = s.convocar_proximo()
    assert conv["ticket_id"] == t1 and conv["mesas"] == ["S1", "S2"]
    assert s.status_mesas()["S1"]["ocupada"] is True and s.status_mesas()["S2"]["ocupada"] is True
    diag = s.diagnostico()
    assert diag["pendentes_total"] == 1 and diag["pessoas_pendentes"] == 4
    assert diag["fila_total"] == 1 and diag["pessoas_aguardando"] == 4

    # Cancelar com reinserir=True libera S1+S2 e devolve t1 à frente de t2!
    canc = s.cancelar_convocacao(t1, reinserir=True)
    assert canc["ticket_id"] == t1
    assert not s.status_mesas()["S1"]["ocupada"] and not s.status_mesas()["S2"]["ocupada"]
    assert [x["ticket_id"] for x in s.listar_fila()] == [t1, t2]

    # Nova convocação chama t1 novamente; confirmar mantém mesas ocupadas e zera pendentes
    conv2 = s.convocar_proximo()
    assert conv2["ticket_id"] == t1
    assert s.confirmar_convocacao(t1)["ticket_id"] == t1
    assert s.listar_pendentes() == []
    diag_fim = s.diagnostico()
    assert diag_fim["pendentes_total"] == 0 and diag_fim["ocupacao"]["pessoas_alocadas"] == 4


def test_integracao_mesclar_alocacoes_transferir_cross_area_e_metricas():
    s = GerenciadorSalao(max_desperdicio=1)
    for mid in ("S1", "S2", "S3"):
        s.adicionar_mesa(mid, 2, combinavel=True, area="Salão")
    s.conectar_mesas("S1", "S2")
    s.conectar_mesas("S2", "S3")
    s.adicionar_mesa("A1", 6, combinavel=False, area="Alpha")

    assert s.alocar_grupo("Ana", 2, area="salão") == ["S1"]
    assert s.alocar_grupo("Bia", 2, area="salão") == ["S2"]
    assert s.alocar_grupo("Cid", 2, area="salão") == ["S3"]

    # Mescla S1+S2 e depois com S3 -> 6 pessoas sob "Grupo Único"
    assert s.mesclar_alocacoes("S1", "S2") == ["S1", "S2"]
    assert s.mesclar_alocacoes("S2", "S3", cliente_final="  Grupo   U\u0301nico ") == ["S1", "S2", "S3"]
    rel = s.relatorio_ocupacao()
    assert rel["pessoas_alocadas"] == 6 and rel["eficiencia_alocacao"] == 100.0

    # Transferência com nova_area=None move para mesa única A1 (1 mesa vence 3 mesas!) na área "alpha"
    assert s.transferir_alocacao("S2", nova_area=None, novas_pessoas=5) == ["A1"]
    st = s.status_mesas()
    assert not st["S1"]["ocupada"] and not st["S2"]["ocupada"] and not st["S3"]["ocupada"]
    assert st["A1"]["ocupada"] is True and st["A1"]["cliente"] == "Grupo Único"
    assert s.relatorio_ocupacao()["por_area"]["alpha"]["eficiencia_alocacao"] == 83.33


def test_integracao_chamar_lote_atomico_preserva_pendentes_e_idempotencia():
    s = GerenciadorSalao(max_preferenciais_consecutivos=2, max_pulos_promocao=1)
    s.adicionar_mesa("M1", 2, area="salao")
    s.adicionar_mesa("M2", 2, area="salao")
    s.adicionar_mesa("M3", 2, area="salao")

    t_p1 = s.entrar_fila("Pref1", 2, preferencial=True, area="salao", chave_idempotencia="k-p1")
    t_c1 = s.entrar_fila("Comum1", 2, preferencial=False, area="salao")
    t_g = s.entrar_fila("Grande", 6, preferencial=False, area="salao")

    assert s.convocar_proximo()["ticket_id"] == t_p1
    # Reenvio idempotente do ticket enquanto pendente devolve mesmo ticket sem reinserir
    assert s.entrar_fila("pref1", 2, preferencial=True, area="SALAO", chave_idempotencia="k-p1") == t_p1
    assert [x["ticket_id"] for x in s.listar_fila()] == [t_c1, t_g]

    # chamar_lote(2, atomico=True) só consegue chamar t_c1 -> falha e reverte sem afetar pendente t_p1 nem M1
    assert s.chamar_lote(2, atomico=True) is None
    assert [x["ticket_id"] for x in s.listar_pendentes()] == [t_p1]
    assert s.status_mesas()["M1"]["ocupada"] is True and not s.status_mesas()["M2"]["ocupada"]

    # Cancelar t_p1 com reinserir=False libera M1 e permite lote de 1 para t_c1
    s.cancelar_convocacao(t_p1, reinserir=False)
    assert not s.status_mesas()["M1"]["ocupada"]
    lote = s.chamar_lote(1, atomico=True)
    assert [x["ticket_id"] for x in lote] == [t_c1] and lote[0]["mesas"] == ["M1"]
    assert s.diagnostico()["pendentes_total"] == 0
