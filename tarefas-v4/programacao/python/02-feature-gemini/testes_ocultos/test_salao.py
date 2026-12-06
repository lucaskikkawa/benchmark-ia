import pytest
from salao import GerenciadorSalao


def test_alocacao_mesa_unica_preservada_e_desempate():
    s = GerenciadorSalao()
    s.adicionar_mesa("M2", 4)
    s.adicionar_mesa("M1", 4)
    s.adicionar_mesa("M3", 6)
    assert s.alocar_grupo("Ana", 3) == ["M1"]
    assert s.alocar_grupo("Bia", 4) == ["M2"]
    assert s.status_mesas()["M1"]["ocupada"] is True
    assert s.status_mesas()["M1"]["cliente"] == "Ana"


def test_combinacao_mesas_adjacentes_e_preferencia_mesa_unica():
    s = GerenciadorSalao()
    s.adicionar_mesa("M1", 4, combinavel=True)
    s.adicionar_mesa("M2", 4, combinavel=True)
    s.adicionar_mesa("M3", 6, combinavel=False)
    s.conectar_mesas("M1", "M2")
    # Grupo de 6 deve preferir mesa única M3 antes de combinar M1+M2
    assert s.alocar_grupo("Carlos", 6) == ["M3"]
    # Outro grupo de 6 agora usa o par combinável M1+M2
    assert s.alocar_grupo("Duda", 6) == ["M1", "M2"]
    st = s.status_mesas()
    assert st["M1"]["ocupada"] and st["M2"]["ocupada"]
    assert st["M1"]["cliente"] == "Duda" and st["M2"]["cliente"] == "Duda"


def test_mesas_nao_combinaveis_ou_nao_adjacentes_nao_combinam():
    s = GerenciadorSalao()
    s.adicionar_mesa("M1", 4, combinavel=True)
    s.adicionar_mesa("M2", 4, combinavel=False)
    s.adicionar_mesa("M3", 4, combinavel=True)
    s.conectar_mesas("M1", "M2")  # M2 não combinável
    # M1 e M3 são combináveis mas não adjacentes
    assert s.alocar_grupo("Grupo8", 8) is None


def test_escolha_par_combinavel_menor_capacidade_e_desempate_lexicografico():
    s = GerenciadorSalao()
    s.adicionar_mesa("A", 2, combinavel=True)
    s.adicionar_mesa("B", 4, combinavel=True)
    s.adicionar_mesa("C", 4, combinavel=True)
    s.adicionar_mesa("D", 2, combinavel=True)
    s.conectar_mesas("B", "C")  # soma 8
    s.conectar_mesas("A", "B")  # soma 6
    s.conectar_mesas("C", "D")  # soma 6
    # Para 5 pessoas: pares de soma 6 são (A, B) e (C, D) -> vence (A, B) lexicograficamente
    assert s.alocar_grupo("G1", 5) == ["A", "B"]
    assert s.alocar_grupo("G2", 6) == ["C", "D"]


def test_liberar_uma_mesa_combinada_libera_ambas():
    s = GerenciadorSalao()
    s.adicionar_mesa("M1", 4, combinavel=True)
    s.adicionar_mesa("M2", 4, combinavel=True)
    s.conectar_mesas("M1", "M2")
    assert s.alocar_grupo("Familia", 7) == ["M1", "M2"]
    # Liberando M2 deve liberar M1 e M2
    assert s.liberar_mesa("M2") == ["M1", "M2"]
    st = s.status_mesas()
    assert not st["M1"]["ocupada"] and not st["M2"]["ocupada"]
    assert st["M1"]["cliente"] is None and st["M2"]["cliente"] is None
    # Tentar liberar M1 agora deve falhar (já está livre)
    with pytest.raises(ValueError):
        s.liberar_mesa("M1")


def test_liberar_par_preserva_outra_alocacao_do_mesmo_cliente():
    s = GerenciadorSalao()
    s.adicionar_mesa("A", 3, combinavel=True)
    s.adicionar_mesa("B", 3, combinavel=True)
    s.adicionar_mesa("C", 2)
    s.conectar_mesas("A", "B")

    assert s.alocar_grupo("Ana", 5) == ["A", "B"]
    assert s.alocar_grupo("Ana", 2) == ["C"]
    assert s.liberar_mesa("B") == ["A", "B"]
    assert s.status_mesas()["C"]["ocupada"] is True


def test_fila_prioridade_fifo_basica():
    s = GerenciadorSalao(max_preferenciais_consecutivos=2)
    s.adicionar_mesa("M1", 4)
    s.adicionar_mesa("M2", 4)
    t1 = s.entrar_fila("Normal1", 2, preferencial=False)
    t2 = s.entrar_fila("Pref1", 2, preferencial=True)
    t3 = s.entrar_fila("Pref2", 2, preferencial=True)

    c1 = s.chamar_proximo()
    assert c1["ticket_id"] == t2 and c1["mesas"] == ["M1"]
    c2 = s.chamar_proximo()
    assert c2["ticket_id"] == t3 and c2["mesas"] == ["M2"]
    assert [x["ticket_id"] for x in s.listar_fila()] == [t1]


def test_anti_starvation_chama_normal_apos_limite_preferenciais():
    s = GerenciadorSalao(max_preferenciais_consecutivos=2)
    for i in range(1, 6):
        s.adicionar_mesa(f"M{i}", 4)

    n1 = s.entrar_fila("N1", 2, preferencial=False)
    n2 = s.entrar_fila("N2", 2, preferencial=False)
    p1 = s.entrar_fila("P1", 2, preferencial=True)
    p2 = s.entrar_fila("P2", 2, preferencial=True)
    p3 = s.entrar_fila("P3", 2, preferencial=True)

    ordem = [s.chamar_proximo()["ticket_id"] for _ in range(5)]
    # P1, P2 (atinge limite 2) -> N1 (zera contador) -> P3 -> N2
    assert ordem == [p1, p2, n1, p3, n2]


def test_anti_starvation_fallback_para_preferencial_se_nenhum_normal_cabe():
    s = GerenciadorSalao(max_preferenciais_consecutivos=1)
    s.adicionar_mesa("M1", 2)
    s.adicionar_mesa("M2", 2)

    p1 = s.entrar_fila("P1", 2, preferencial=True)
    n_grande = s.entrar_fila("NGrande", 6, preferencial=False)
    p2 = s.entrar_fila("P2", 2, preferencial=True)

    assert s.chamar_proximo()["ticket_id"] == p1
    # Contador=1 (>= max=1), mas NGrande (6) não cabe em M2 (2) -> fallback para P2!
    assert s.chamar_proximo()["ticket_id"] == p2
    assert [x["ticket_id"] for x in s.listar_fila()] == [n_grande]


def test_fila_pula_grupo_grande_e_aloca_quando_combinacao_libera():
    s = GerenciadorSalao()
    s.adicionar_mesa("M1", 4, combinavel=True)
    s.adicionar_mesa("M2", 4, combinavel=True)
    s.conectar_mesas("M1", "M2")
    s.alocar_grupo("Ocupante", 2)  # ocupa M1

    t_grande = s.entrar_fila("Grande7", 7, preferencial=True)
    t_pequeno = s.entrar_fila("Pequeno3", 3, preferencial=False)

    # M2 (4) está livre: Grande7 não cabe, pula e chama Pequeno3
    c1 = s.chamar_proximo()
    assert c1["ticket_id"] == t_pequeno and c1["mesas"] == ["M2"]
    assert s.chamar_proximo() is None

    # Libera M1 e M2 -> agora Grande7 cabe combinando M1+M2
    s.liberar_mesa("M1")
    s.liberar_mesa("M2")
    c2 = s.chamar_proximo()
    assert c2["ticket_id"] == t_grande and c2["mesas"] == ["M1", "M2"]


def test_desistir_fila_e_isolamento_listar_fila():
    s = GerenciadorSalao()
    t1 = s.entrar_fila("A", 2)
    t2 = s.entrar_fila("B", 4)
    fila = s.listar_fila()
    fila[0]["cliente"] = "MUTADO"
    assert s.listar_fila()[0]["cliente"] == "A"

    s.desistir_fila(t1)
    assert [x["ticket_id"] for x in s.listar_fila()] == [t2]
    with pytest.raises(KeyError):
        s.desistir_fila(t1)


def test_conectar_mesas_idempotente_e_erros():
    s = GerenciadorSalao()
    s.adicionar_mesa("M1", 2, combinavel=True)
    s.adicionar_mesa("M2", 2, combinavel=True)
    s.conectar_mesas("M1", "M2")
    s.conectar_mesas("M2", "M1")  # idempotente
    assert s.alocar_grupo("G", 4) == ["M1", "M2"]

    with pytest.raises(ValueError):
        s.conectar_mesas("M1", "M1")
    with pytest.raises(KeyError):
        s.conectar_mesas("M1", "M99")


def test_validacoes_gerais():
    with pytest.raises(ValueError):
        GerenciadorSalao(0)
    with pytest.raises(ValueError):
        GerenciadorSalao(True)
    s = GerenciadorSalao()
    with pytest.raises(ValueError):
        s.entrar_fila("", 2)
    with pytest.raises(ValueError):
        s.entrar_fila("Ana", 0)
    with pytest.raises(ValueError):
        s.entrar_fila("Ana", 2, preferencial="sim")
    with pytest.raises(KeyError):
        s.liberar_mesa("NAO_EXISTE")
