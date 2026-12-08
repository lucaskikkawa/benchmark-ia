import os
import random
import subprocess
import sys
import unicodedata
import pytest

import agenda_clinica
import consultas
import horarios
from agenda_clinica import AgendaClinica, ConflitoAgendaError, filtrar_e_ordenar_consultas
from consultas import RepositorioConsultas


# =============================================================================
# TESTES POR ETAPA (11 testes — 50%): cada módulo testado isoladamente
# com entradas fixas definidas no próprio teste (sem cascata entre etapas).
# =============================================================================

# --- Etapa 1: horarios.py (5 testes) ---

def test_etapa_horarios_para_minutos_e_para_hhmm():
    assert horarios.para_minutos("00:00") == 0
    assert horarios.para_minutos("08:30") == 510
    assert horarios.para_minutos("23:59") == 1439
    assert horarios.para_minutos("24:00") == 1440

    assert horarios.para_hhmm(0) == "00:00"
    assert horarios.para_hhmm(510) == "08:30"
    assert horarios.para_hhmm(1440) == "24:00"

    for invalido in ("8:00", "08:5", "24:01", "25:00", "12:60", "-1:00", "٠٨:٠٠", 800, None):
        with pytest.raises(ValueError) as ei:
            horarios.para_minutos(invalido)
        assert type(ei.value) is ValueError

    for min_inv in (-1, 1441, True, False, "08:00", 8.5):
        with pytest.raises(ValueError) as ei:
            horarios.para_hhmm(min_inv)
        assert type(ei.value) is ValueError


def test_etapa_horarios_normalizacao_nomes_e_chave_idempotencia():
    exib, chave = horarios.normalizar_nome("  Dra.\t A\u0301lvaro   MU\u0308LLER\n ")
    assert exib == "Dra. Álvaro MÜLLER"
    assert chave == "dra. álvaro müller"
    assert unicodedata.is_normalized("NFC", exib)
    assert unicodedata.is_normalized("NFC", chave)

    # Equivalência entre NFD e NFC + casefold (ex.: ß -> ss)
    _, k_nfd = horarios.normalizar_nome("DR. STRA\u00dfE   E\u0301")
    _, k_nfc = horarios.normalizar_nome("dr. strasse é")
    assert k_nfd == k_nfc

    for nome_inv in ("", "   \t\n ", None, 123):
        with pytest.raises(ValueError) as ei:
            horarios.normalizar_nome(nome_inv)
        assert type(ei.value) is ValueError

    assert horarios.normalizar_chave_idempotencia(None) is None
    assert horarios.normalizar_chave_idempotencia("  req-e\u0301-1 ") == "req-é-1"
    assert horarios.normalizar_chave_idempotencia("REQ-É-1") != horarios.normalizar_chave_idempotencia("req-é-1")

    for chave_inv in ("", "   ", 42):
        with pytest.raises(ValueError) as ei:
            horarios.normalizar_chave_idempotencia(chave_inv)
        assert type(ei.value) is ValueError


def test_etapa_horarios_validar_data_e_gerar_datas_mensais():
    assert horarios.validar_data("2024-02-29") == "2024-02-29"
    assert horarios.validar_data("2000-02-29") == "2000-02-29"

    for data_inv in (
        "2023-02-29",
        "1900-02-29",
        "2026-04-31",
        "2026-13-01",
        "2026-00-10",
        "2026-5-01",
        "2026-05-01T09:00:00Z",
        "٢٠٢٤-٠٢-٢٩",
        20260501,
    ):
        with pytest.raises(ValueError) as ei:
            horarios.validar_data(data_inv)
        assert type(ei.value) is ValueError

    # Preserva dia-alvo original com clamping em meses curtos e virada de ano
    assert horarios.gerar_datas_mensais("2024-01-31", 5) == [
        "2024-01-31",
        "2024-02-29",
        "2024-03-31",
        "2024-04-30",
        "2024-05-31",
    ]
    assert horarios.gerar_datas_mensais("2022-11-30", 5) == [
        "2022-11-30",
        "2022-12-30",
        "2023-01-30",
        "2023-02-28",
        "2023-03-30",
    ]
    assert horarios.gerar_datas_mensais("1900-01-31", 2) == ["1900-01-31", "1900-02-28"]
    assert horarios.gerar_datas_mensais("2000-01-31", 2) == ["2000-01-31", "2000-02-29"]

    for args_inv in (("9999-12-15", 2), ("2026-01-10", 0), ("2026-01-10", True), ("2026-02-29", 2)):
        with pytest.raises(ValueError) as ei:
            horarios.gerar_datas_mensais(*args_inv)
        assert type(ei.value) is ValueError


def test_etapa_horarios_intervalos_sobrepoem():
    # Semiabertos adjacentes sem buffer não sobrepõem
    assert horarios.intervalos_sobrepoem(540, 570, 570, 600, 0) is False
    assert horarios.intervalos_sobrepoem(570, 600, 540, 570, 0) is False
    # Sobreposição real
    assert horarios.intervalos_sobrepoem(540, 575, 570, 600, 0) is True
    # Buffer simétrico: antes e depois de [600, 630) com buffer 15
    assert horarios.intervalos_sobrepoem(640, 670, 600, 630, 15) is True
    assert horarios.intervalos_sobrepoem(645, 675, 600, 630, 15) is False
    assert horarios.intervalos_sobrepoem(560, 590, 600, 630, 15) is True
    assert horarios.intervalos_sobrepoem(555, 585, 600, 630, 15) is False

    for bad in (
        (600, 600, 610, 640, 0),
        (600, 630, 640, 610, 0),
        (600, 630, 640, 670, -1),
        (600, 630, 640, 670, True),
        (True, 630, 640, 670, 0),
    ):
        with pytest.raises(ValueError) as ei:
            horarios.intervalos_sobrepoem(*bad)
        assert type(ei.value) is ValueError


def test_etapa_horarios_gerar_slots():
    # Ancorado ao expediente e encerrando exatamente em 24:00 (1440)
    assert horarios.gerar_slots(1390, 1440, 30, 20) == [1390, 1410]
    assert horarios.gerar_slots(480, 600, 30, 30) == [480, 510, 540, 570]
    assert horarios.gerar_slots(480, 500, 30, 15) == []

    for bad in (
        (600, 600, 30, 15),
        (600, 500, 30, 15),
        (0, 1441, 30, 15),
        (480, 600, 0, 15),
        (480, 600, 30, 0),
        (480, 600, True, 15),
    ):
        with pytest.raises(ValueError) as ei:
            horarios.gerar_slots(*bad)
        assert type(ei.value) is ValueError


# --- Etapa 2: consultas.py (4 testes) ---

def test_etapa_consultas_contrato_juncao_e_validacoes_puras():
    assert issubclass(consultas.ConflitoAgendaError, ValueError)

    for bad_init in ((600, 600, 10), (700, 600, 10), (0, 1441, 10), (480, 1080, -1), (480, 1080, True)):
        with pytest.raises(ValueError) as ei:
            RepositorioConsultas(*bad_init)
        assert type(ei.value) is ValueError

    repo = RepositorioConsultas(480, 1080, 10)
    # Chaves não normalizadas (maiúscula, NFD, espaços sobrando) devem levantar ValueError puro
    for bad_key in ("Dra. Ana", "  dra. ana ", "dra.  ana", "dra. a\u0301na", ""):
        with pytest.raises(ValueError) as ei:
            repo.adicionar_bloqueio("2026-05-01", bad_key, 540, 570)
        assert type(ei.value) is ValueError

        with pytest.raises(ValueError) as ei:
            repo.validar_agendamento("2026-05-01", bad_key, "p1", 400, 430, False)
        assert type(ei.value) is ValueError

    # Registro intermediário incompleto ou incompatível com chave normalizada -> ValueError puro
    base = {
        "data": "2026-05-01",
        "medico": "Dra. Ana",
        "medico_key": "dra. ana",
        "paciente": "João",
        "paciente_key": "joão",
        "inicio_min": 540,
        "duracao_min": 30,
        "urgencia": False,
    }
    incompletos = [
        {k: v for k, v in base.items() if k != "paciente_key"},
        {**base, "medico_key": "Dra. Ana"},
        {**base, "medico": "Dra.   Ana"},
        {**base, "paciente": "Maria"},
        {**base, "urgencia": "nao"},
        {**base, "duracao_min": 0},
        {**base, "inicio_min": True},
    ]
    for reg in incompletos:
        with pytest.raises(ValueError) as ei:
            repo.criar_consulta(reg)
        assert type(ei.value) is ValueError


def test_etapa_consultas_bloqueios_conflitos_urgencia_e_paciente():
    repo = RepositorioConsultas(480, 1080, 15)
    c1 = repo.criar_consulta({
        "data": "2026-05-10",
        "medico": "Dr. A",
        "medico_key": "dr. a",
        "paciente": "Carlos",
        "paciente_key": "carlos",
        "inicio_min": 600,
        "duracao_min": 30,
        "urgencia": False,
    })

    # Bloqueio sobrepondo consulta ativa falha sem gravar; adjacente e fora do expediente são aceitos
    with pytest.raises(consultas.ConflitoAgendaError):
        repo.adicionar_bloqueio("2026-05-10", "dr. a", 585, 615)
    assert repo.tem_conflito_medico("2026-05-10", "dr. a", 555, 585, False) is False

    repo.adicionar_bloqueio("2026-05-10", "dr. a", 630, 660)
    repo.adicionar_bloqueio("2026-05-10", "dr. a", 1080, 1140)
    # Conflito de médico: buffer simétrico antes/depois para normal, dispensado em urgência
    assert repo.tem_conflito_medico("2026-05-10", "dr. a", 560, 590, urgencia=False) is True
    assert repo.tem_conflito_medico("2026-05-10", "dr. a", 555, 585, urgencia=False) is False
    assert repo.tem_conflito_medico("2026-05-10", "dr. a", 570, 600, urgencia=True) is False
    assert repo.tem_conflito_medico("2026-05-10", "dr. a", 585, 615, urgencia=True) is True
    # Bloqueio impede mesmo com urgência; outra data está livre
    assert repo.tem_conflito_medico("2026-05-10", "dr. a", 630, 660, urgencia=True) is True
    assert repo.tem_conflito_medico("2026-05-11", "dr. a", 600, 630, urgencia=False) is False
    # ignorar_id desconsidera a própria consulta
    assert repo.tem_conflito_medico("2026-05-10", "dr. a", 600, 630, urgencia=False, ignorar_id=c1["id"]) is False

    # Conflito de paciente na mesma data sem buffer e isolado por data
    assert repo.tem_conflito_paciente("2026-05-10", "carlos", 615, 645) is True
    assert repo.tem_conflito_paciente("2026-05-10", "carlos", 630, 660) is False
    assert repo.tem_conflito_paciente("2026-05-11", "carlos", 600, 630) is False
    assert repo.tem_conflito_paciente("2026-05-10", "carlos", 600, 630, ignorar_id=c1["id"]) is False


def test_etapa_consultas_criar_obter_cancelar_e_isolamento():
    repo = RepositorioConsultas(480, 1080, 10)
    criada = repo.criar_consulta({
        "data": "2026-06-01",
        "medico": "Dra. Ana",
        "medico_key": "dra. ana",
        "paciente": "Lucas",
        "paciente_key": "lucas",
        "inicio_min": 540,
        "duracao_min": 30,
        "urgencia": True,
    })
    assert set(criada.keys()) == {
        "id", "data", "medico", "medico_key", "paciente", "paciente_key",
        "inicio", "fim", "inicio_min", "fim_min", "duracao_min", "urgencia",
    }
    assert criada["inicio"] == "09:00" and criada["fim"] == "09:30" and criada["fim_min"] == 570

    # Cópia defensiva em criar_consulta, obter_consulta e todas_consultas
    criada["paciente"] = "MUTADO"
    obtida = repo.obter_consulta(criada["id"])
    assert obtida["paciente"] == "Lucas"
    obtida["medico"] = "OUTRO"
    assert repo.todas_consultas()[0]["medico"] == "Dra. Ana"

    # Cancelamento libera médico e paciente e levanta KeyError em repetição ou inexistente
    removida = repo.cancelar_consulta(criada["id"])
    assert removida["id"] == criada["id"]
    assert repo.tem_conflito_medico("2026-06-01", "dra. ana", 540, 570) is False
    assert repo.tem_conflito_paciente("2026-06-01", "lucas", 540, 570) is False
    with pytest.raises(KeyError):
        repo.cancelar_consulta(criada["id"])
    with pytest.raises(KeyError):
        repo.obter_consulta("INEXISTENTE")


def test_etapa_consultas_remarcar_atomico_e_precedencia():
    repo = RepositorioConsultas(480, 1080, 15)
    c1 = repo.criar_consulta({
        "data": "2026-05-01",
        "medico": "Dr. A",
        "medico_key": "dr. a",
        "paciente": "Maria",
        "paciente_key": "maria",
        "inicio_min": 540,
        "duracao_min": 30,
        "urgencia": True,
    })
    repo.adicionar_bloqueio("2026-05-02", "dr. a", 540, 570)

    # Deslocamento parcial sobre o próprio horário preserva ID e urgência
    atual = repo.remarcar_consulta(c1["id"], "2026-05-01", 555, 30)
    assert atual["id"] == c1["id"] and atual["inicio"] == "09:15" and atual["fim"] == "09:45" and atual["urgencia"] is True

    # Falha por conflito ou data inválida mantém consulta e índices intactos
    with pytest.raises(consultas.ConflitoAgendaError):
        repo.remarcar_consulta(c1["id"], "2026-05-02", 555, 30)
    with pytest.raises(ValueError) as ei:
        repo.remarcar_consulta(c1["id"], "2026-02-29", 555, 30)
    assert type(ei.value) is ValueError
    assert repo.obter_consulta(c1["id"])["data"] == "2026-05-01"

    # Mudança de data bem-sucedida atualiza índices e libera data antiga
    movida = repo.remarcar_consulta(c1["id"], "2026-05-02", 600, 45)
    assert movida["data"] == "2026-05-02" and movida["fim"] == "10:45"
    assert repo.tem_conflito_medico("2026-05-01", "dr. a", 555, 585) is False
    assert repo.tem_conflito_paciente("2026-05-01", "maria", 555, 585) is False
    assert repo.tem_conflito_medico("2026-05-02", "dr. a", 600, 645, urgencia=True) is True

    # Precedência: KeyError antes de ValueError para ID inexistente
    with pytest.raises(KeyError):
        repo.remarcar_consulta("NAO_EXISTE", "2026-02-29", -5, 0)


# --- Etapa 3: agenda_clinica.py (2 testes) ---

def test_etapa_agenda_filtrar_ordenar_janela_semiaberta_e_projecao():
    registros_fixos = [
        {
            "id": "C0001", "data": "2026-05-10", "medico": "Dr. Bruno", "medico_key": "dr. bruno",
            "paciente": "P2", "paciente_key": "p2", "inicio": "09:00", "fim": "09:30",
            "inicio_min": 540, "fim_min": 570, "duracao_min": 30, "urgencia": False,
        },
        {
            "id": "C0002", "data": "2026-05-10", "medico": "Dra. Ana", "medico_key": "dra. ana",
            "paciente": "P1", "paciente_key": "p1", "inicio": "09:00", "fim": "09:30",
            "inicio_min": 540, "fim_min": 570, "duracao_min": 30, "urgencia": False,
        },
        {
            "id": "C0003", "data": "2026-05-10", "medico": "Dr. Zeca", "medico_key": "dr. zeca",
            "paciente": "P3", "paciente_key": "p3", "inicio": "09:00", "fim": "09:30",
            "inicio_min": 540, "fim_min": 570, "duracao_min": 30, "urgencia": True,
        },
        {
            "id": "C0004", "data": "2026-05-10", "medico": "Dr. Carlos", "medico_key": "dr. carlos",
            "paciente": "P4", "paciente_key": "p4", "inicio": "09:00", "fim": "09:30",
            "inicio_min": 540, "fim_min": 570, "duracao_min": 30, "urgencia": True,
        },
        {
            "id": "C0005", "data": "2026-05-11", "medico": "Dr. A", "medico_key": "dr. a",
            "paciente": "P1", "paciente_key": "p1", "inicio": "08:00", "fim": "08:30",
            "inicio_min": 480, "fim_min": 510, "duracao_min": 30, "urgencia": False,
        },
        {
            "id": "C0006", "data": "2026-05-12", "medico": "Dr. A", "medico_key": "dr. a",
            "paciente": "P1", "paciente_key": "p1", "inicio": "08:00", "fim": "08:30",
            "inicio_min": 480, "fim_min": 510, "duracao_min": 30, "urgencia": False,
        },
    ]

    # Janela semiaberta [2026-05-10, 2026-05-12): inclui 10 e 11, exclui 12; urgências primeiro
    res = filtrar_e_ordenar_consultas(registros_fixos, data_inicio="2026-05-10", data_fim="2026-05-12")
    assert [c["id"] for c in res] == ["C0004", "C0003", "C0001", "C0002", "C0005"]
    # Projeção pública exata de 8 chaves (sem *_key nem *_min) e cópia independente
    assert set(res[0].keys()) == {"id", "data", "medico", "paciente", "inicio", "fim", "duracao_min", "urgencia"}
    res[0]["paciente"] = "MUTADO"
    assert registros_fixos[3]["paciente"] == "P4"

    # Filtro por medico_key normalizado e janela vazia quando data_inicio == data_fim
    assert [c["id"] for c in filtrar_e_ordenar_consultas(registros_fixos, medico_key="dr. a")] == ["C0005", "C0006"]
    assert filtrar_e_ordenar_consultas(registros_fixos, data_inicio="2026-05-10", data_fim="2026-05-10") == []


def test_etapa_agenda_propagacao_excecao_e_contrato_filtro():
    # Mesma classe de exceção propagada entre camadas
    assert agenda_clinica.ConflitoAgendaError is consultas.ConflitoAgendaError

    # Contrato de junção em filtrar_e_ordenar_consultas: medico_key não normalizado ou datas inválidas -> ValueError puro
    for kwargs in (
        {"medico_key": "Dra. Ana"},
        {"medico_key": "  dra. ana "},
        {"data_inicio": "2026-02-29"},
        {"data_fim": "2026-04-31"},
        {"data_inicio": "2026-05-12", "data_fim": "2026-05-11"},
    ):
        with pytest.raises(ValueError) as ei:
            filtrar_e_ordenar_consultas([], **kwargs)
        assert type(ei.value) is ValueError


# =============================================================================
# TESTES DE INTEGRAÇÃO (11 testes — 50%): fluxo ponta a ponta via AgendaClinica
# =============================================================================

def test_integracao_agendamento_normalizacao_nfc_e_listagem_publica():
    ag = AgendaClinica("08:00", "18:00", intervalo_higienizacao_min=15)
    c1 = ag.agendar("  Dra.\t A\u0301lvaro   MU\u0308LLER ", "  Jose\u0301   da   Silva\n ", "09:00", 30)

    with pytest.raises(ConflitoAgendaError):
        ag.agendar("dra. álvaro müller", "Outro", "09:35", 30)
    with pytest.raises(ConflitoAgendaError):
        ag.agendar("Dr. Outro", "JOSÉ DA SILVA", "09:15", 30)

    lista = ag.listar_consultas("  DRA. ÁLVARO müller  ")
    assert len(lista) == 1
    assert lista[0] == {
        "id": c1,
        "data": "2000-01-01",
        "medico": "Dra. Álvaro MÜLLER",
        "paciente": "José da Silva",
        "inicio": "09:00",
        "fim": "09:30",
        "duracao_min": 30,
        "urgencia": False,
    }
    assert unicodedata.is_normalized("NFC", lista[0]["medico"])
    assert unicodedata.is_normalized("NFC", lista[0]["paciente"])


def test_integracao_buffer_simetrico_adjacentes_e_urgencia():
    ag0 = AgendaClinica("08:00", "12:00", intervalo_higienizacao_min=0)
    ag0.agendar("Dr. João", "P1", "09:00", 30)
    ag0.agendar("Dr. João", "P2", "09:30", 30)
    ag0.agendar("Dr. João", "P3", "08:30", 30)
    assert len(ag0.listar_consultas("Dr. João")) == 3

    ag = AgendaClinica("08:00", "13:00", intervalo_higienizacao_min=15)
    ag.agendar("Dr. A", "P1", "10:00", 30, urgencia=False)
    with pytest.raises(ConflitoAgendaError):
        ag.agendar("Dr. A", "P2", "10:40", 30)
    with pytest.raises(ConflitoAgendaError):
        ag.agendar("Dr. A", "P3", "09:20", 30)

    # Urgência dispensa buffer nos dois sentidos (antes/depois de normal e normal adjacente à urgência)
    ag.agendar("Dr. A", "P2", "09:30", 30, urgencia=True)
    ag.agendar("Dr. A", "P3", "10:30", 30, urgencia=True)
    ag.agendar("Dr. A", "P4", "09:00", 30, urgencia=False)
    ag.agendar("Dr. A", "P5", "11:00", 30, urgencia=False)

    # Urgência ainda respeita sobreposição real, expediente, bloqueio e paciente
    ag.adicionar_bloqueio("Dr. A", "12:00", "12:30")
    ag.agendar("Dr. B", "Carlos", "08:00", 30)
    for fn in (
        lambda: ag.agendar("Dr. A", "P6", "09:45", 20, urgencia=True),
        lambda: ag.agendar("Dr. A", "P6", "12:45", 30, urgencia=True),
        lambda: ag.agendar("Dr. A", "P6", "12:15", 30, urgencia=True),
        lambda: ag.agendar("Dr. A", "carlos", "08:15", 30, urgencia=True),
    ):
        with pytest.raises(ConflitoAgendaError):
            fn()
    ag.agendar("Dr. A", "Carlos", "08:30", 30, urgencia=True)
    assert len(ag.listar_consultas("Dr. A")) == 6


def test_integracao_bloqueios_ciclo_de_vida_e_isolamento_por_data():
    ag = AgendaClinica("08:00", "18:00", intervalo_higienizacao_min=10)
    ag.adicionar_bloqueio("Dr. Rui", "12:00", "13:00", data="2026-05-10")
    c1 = ag.agendar("Dr. Rui", "P1", "11:30", 30, data="2026-05-10")
    ag.agendar("Dr. Rui", "P2", "13:00", 30, data="2026-05-10")
    ag.agendar("Dr. Rui", "P1", "12:00", 30, data="2026-05-11")

    with pytest.raises(ConflitoAgendaError):
        ag.adicionar_bloqueio("  dr.  rui ", "11:00", "11:45", data="2026-05-10")
    # Bloqueio rejeitado não pode impedir agendamento às 10:50
    ag.agendar("Dr. Rui", "P4", "10:50", 30, data="2026-05-10")

    ag.cancelar(c1)
    ag.adicionar_bloqueio("dr. rui", "11:30", "12:00", data="2026-05-10")
    with pytest.raises(ConflitoAgendaError):
        ag.agendar("Dr. Rui", "P5", "11:30", 30, data="2026-05-10")


def test_integracao_limites_expediente_ate_24h_e_disponibilidade():
    ag = AgendaClinica("23:10", "24:00", intervalo_higienizacao_min=15)
    assert ag.horarios_disponiveis("Dra. Ana", 30, 20) == ["23:10", "23:30"]
    ag.agendar("Dra. Ana", "P1", "23:30", 30)
    assert ag.listar_consultas()[0]["fim"] == "24:00"
    with pytest.raises(ConflitoAgendaError):
        ag.agendar("Dra. Bia", "P2", "23:05", 30)
    with pytest.raises(ConflitoAgendaError):
        ag.agendar("Dra. Bia", "P3", "23:35", 30)


def test_integracao_horarios_disponiveis_bloqueios_urgencia_paciente_e_data():
    ag = AgendaClinica("08:00", "11:00", intervalo_higienizacao_min=15)
    ag.adicionar_bloqueio("Dr. A", "09:00", "09:30", data="2026-08-10")
    ag.agendar("Dr. A", "P1", "10:00", 30, urgencia=False, data="2026-08-10")
    ag.agendar("Dr. B", "Mari\u0301a Clara", "08:30", 30, data="2026-08-10")

    assert ag.horarios_disponiveis("dr. a", 30, 15, urgencia=False, data="2026-08-10") == ["08:00", "08:15", "08:30"]
    assert ag.horarios_disponiveis("dr. a", 30, 15, urgencia=True, data="2026-08-10") == [
        "08:00", "08:15", "08:30", "09:30", "10:30",
    ]
    assert ag.horarios_disponiveis("Dr. A", 30, 15, urgencia=True, paciente="  maría   clara ", data="2026-08-10") == [
        "08:00", "09:30", "10:30",
    ]
    assert ag.horarios_disponiveis("Dr. A", 30, 60, data="2026-08-11") == ["08:00", "09:00", "10:00"]


def test_integracao_remarcar_cancelar_atomicidade_e_mudanca_data():
    ag = AgendaClinica("08:00", "13:00", intervalo_higienizacao_min=15)
    cid = ag.agendar("Dr. A", "Maria", "09:00", 30, urgencia=True, data="2026-05-01")
    ag.adicionar_bloqueio("Dr. A", "09:00", "09:30", data="2026-05-02")

    atual = ag.remarcar(cid, "09:15")
    assert atual == {
        "id": cid, "data": "2026-05-01", "medico": "Dr. A", "paciente": "Maria",
        "inicio": "09:15", "fim": "09:45", "duracao_min": 30, "urgencia": True,
    }
    atual["paciente"] = "MUTADO"
    assert ag.listar_consultas()[0]["paciente"] == "Maria"

    with pytest.raises(ConflitoAgendaError):
        ag.remarcar(cid, "09:15", nova_data="2026-05-02")
    with pytest.raises(ValueError) as ei:
        ag.remarcar(cid, "09:15", nova_data="2026-02-29")
    assert type(ei.value) is ValueError

    movida = ag.remarcar(cid, "10:00", 45, nova_data="2026-05-02")
    assert movida["data"] == "2026-05-02" and movida["fim"] == "10:45"
    # Data antiga liberada para médico e paciente
    c2 = ag.agendar("Dr. A", "Maria", "09:15", 30, data="2026-05-01")
    ag.cancelar(c2)
    ag.agendar("Dr. B", "Maria", "09:15", 30, data="2026-05-01")


def test_integracao_recorrencia_mensal_bissextos_e_atomicidade():
    ag = AgendaClinica("08:00", "18:00", intervalo_higienizacao_min=15)
    ids = ag.agendar_recorrencia_mensal("Dra. Ana", "P1", "2024-01-31", "09:00", 30, repeticoes=5)
    assert len(ids) == 5
    assert [c["data"] for c in ag.listar_consultas("Dra. Ana")] == [
        "2024-01-31", "2024-02-29", "2024-03-31", "2024-04-30", "2024-05-31",
    ]

    # Bloqueio apenas na 3ª ocorrência impede toda a recorrência e não consome a chave
    ag.adicionar_bloqueio("Dr. Bruno", "09:15", "09:45", data="2024-03-31")
    with pytest.raises(ConflitoAgendaError):
        ag.agendar_recorrencia_mensal(
            "Dr. Bruno", "P2", "2024-01-31", "09:00", 30, repeticoes=4, chave_idempotencia="rec-atom"
        )
    assert ag.listar_consultas("Dr. Bruno") == []

    ids_ok = ag.agendar_recorrencia_mensal(
        "Dr. Bruno", "P2", "2024-01-31", "10:00", 30, repeticoes=4, chave_idempotencia="rec-atom"
    )
    assert len(ids_ok) == 4 and len(ag.listar_consultas("Dr. Bruno")) == 4


def test_integracao_idempotencia_agendar_e_recorrencia_cross_op():
    ag = AgendaClinica("08:00", "18:00")
    c1 = ag.agendar("Dra. Jose\u0301", "P1", "09:00", 30, data="2026-05-01", chave_idempotencia="  req-e\u0301-1 ")
    c1_dup = ag.agendar("  dra.   josé ", " p1 ", "09:00", 30, data="2026-05-01", chave_idempotencia="req-é-1")
    assert c1_dup == c1 and len(ag.listar_consultas()) == 1

    # Mesmo após cancelar e outro ocupar o horário, reenvio retorna ID original
    ag.cancelar(c1)
    ag.agendar("Dra. José", "Outro", "09:00", 30, data="2026-05-01")
    assert ag.agendar("Dra. José", "P1", "09:00", 30, data="2026-05-01", chave_idempotencia="req-é-1") == c1

    # Divergência de payload -> ConflitoAgendaError; caixa diferente na chave -> nova operação
    with pytest.raises(ConflitoAgendaError):
        ag.agendar("Dra. José", "P1", "09:00", 45, data="2026-05-01", chave_idempotencia="req-é-1")
    c2 = ag.agendar("Dra. José", "P1", "11:00", 30, data="2026-05-01", chave_idempotencia="REQ-É-1")
    assert c2 != c1

    # Falha não consome chave; recorrência retorna cópia nova; reuso cruzado entre operações falha
    with pytest.raises(ConflitoAgendaError):
        ag.agendar("Dra. José", "P2", "11:00", 30, data="2026-05-01", chave_idempotencia="k-livre")
    ag.agendar("Dra. José", "P2", "12:00", 30, data="2026-05-01", chave_idempotencia="k-livre")

    r1 = ag.agendar_recorrencia_mensal("Dr. C", "P3", "2026-01-15", "09:00", 30, 3, chave_idempotencia="k-rec")
    r2 = ag.agendar_recorrencia_mensal("dr. c", "p3", "2026-01-15", "09:00", 30, 3, chave_idempotencia="k-rec")
    assert r1 == r2 and r1 is not r2
    with pytest.raises(ConflitoAgendaError):
        ag.agendar("Dr. C", "P3", "09:00", 30, data="2026-01-15", chave_idempotencia="k-rec")
    with pytest.raises(ConflitoAgendaError):
        ag.agendar_recorrencia_mensal("Dra. José", "P1", "2026-05-01", "11:00", 30, 1, chave_idempotencia="REQ-É-1")


def test_integracao_precedencia_estrita_erros_em_todas_camadas():
    for bad_args in (("18:00", "08:00", 10), ("8:00", "18:00", 10), ("08:00", "24:01", 10), ("08:00", "18:00", True)):
        with pytest.raises(ValueError) as ei:
            AgendaClinica(*bad_args)
        assert type(ei.value) is ValueError

    ag = AgendaClinica("08:00", "12:00", 10)
    ag.adicionar_bloqueio("Dr. A", "08:00", "12:00", data="2026-05-01")
    ag.agendar("Dr. B", "P1", "09:00", 30, data="2026-05-01", chave_idempotencia="k1")

    # (2) ValueError puro precede (3) chave_idempotencia divergente e (4) ConflitoAgendaError
    for fn in (
        lambda: ag.agendar("Dr. A", "P1", "07:00", 0, data="2026-05-01", chave_idempotencia="k1"),
        lambda: ag.agendar("Dr. A", "P1", "09:00", True, data="2026-05-01", chave_idempotencia="k1"),
        lambda: ag.agendar("Dr. A", "P1", "09:00", 30, urgencia="sim", chave_idempotencia="k1"),
        lambda: ag.agendar("Dr. A", "P1", "09:00", 30, data="2026-02-29", chave_idempotencia="k1"),
        lambda: ag.agendar("Dr. A", "P1", "09:00", 30, chave_idempotencia="   "),
        lambda: ag.agendar_recorrencia_mensal("Dr. A", "P1", "2026-05-01", "09:00", 30, 0, chave_idempotencia="k1"),
        lambda: ag.adicionar_bloqueio("Dr. A", "12:00", "12:00"),
        lambda: ag.horarios_disponiveis("Dr. A", 30, passo_min=0),
        lambda: ag.horarios_disponiveis("Dr. A", 30, urgencia=1),
        lambda: ag.listar_consultas(data_inicio="2026-05-10", data_fim="2026-05-09"),
    ):
        with pytest.raises(ValueError) as ei:
            fn()
        assert type(ei.value) is ValueError

    # (1) KeyError em remarcar/cancelar precede ValueError
    with pytest.raises(KeyError):
        ag.remarcar("NAO_EXISTE", "99:99", -10, nova_data="invalida")
    with pytest.raises(KeyError):
        ag.cancelar("NAO_EXISTE")


def test_integracao_invariantes_oraculo_multidias_com_seed():
    rng = random.Random(20260401)
    inicio_exp, fim_exp, buf = 8 * 60, 16 * 60, 10
    ag = AgendaClinica("08:00", "16:00", intervalo_higienizacao_min=buf)

    oraculo_bloqueios: list[tuple[str, str, int, int]] = []
    oraculo_consultas: dict[str, dict] = {}
    datas_pool = ["2024-02-28", "2024-02-29", "2024-03-01"]
    medicos_raw = ["Dra. Ana", "  dra.  ana ", "Dr. Jose\u0301", "DR. JOSÉ", "Dr. Élvis"]
    pacientes_raw = ["P1", " p1 ", "P2", "P3", "P4", "P5"]

    def norm_key(s: str) -> str:
        return unicodedata.normalize("NFC", " ".join(s.split())).casefold()

    def fmt(m: int) -> str:
        return f"{m // 60:02d}:{m % 60:02d}"

    def pode(dt: str, mk: str, pk: str | None, s: int, e: int, urg: bool, ignore: str | None = None) -> bool:
        if s < inicio_exp or e > fim_exp:
            return False
        if any(bdt == dt and bmk == mk and s < be and bs < e for bdt, bmk, bs, be in oraculo_bloqueios):
            return False
        for cid, c in oraculo_consultas.items():
            if cid == ignore or c["dt"] != dt:
                continue
            if c["mk"] == mk:
                b = 0 if (urg or c["urg"]) else buf
                if s < c["e"] + b and c["s"] < e + b:
                    return False
            if pk is not None and c["pk"] == pk and s < c["e"] and c["s"] < e:
                return False
        return True

    for _ in range(180):
        op = rng.choices(["agendar", "bloqueio", "remarcar", "cancelar"], weights=[55, 15, 20, 10])[0]
        if op == "agendar":
            dt, m, p = rng.choice(datas_pool), rng.choice(medicos_raw), rng.choice(pacientes_raw)
            s, dur, urg = rng.randrange(450, 960, 10), rng.choice([20, 30, 40]), rng.choice([False, False, True])
            if pode(dt, norm_key(m), norm_key(p), s, s + dur, urg):
                cid = ag.agendar(m, p, fmt(s), dur, urgencia=urg, data=dt)
                oraculo_consultas[cid] = {
                    "dt": dt, "mk": norm_key(m), "pk": norm_key(p), "s": s, "e": s + dur, "dur": dur, "urg": urg,
                }
            else:
                with pytest.raises(ConflitoAgendaError):
                    ag.agendar(m, p, fmt(s), dur, urgencia=urg, data=dt)
        elif op == "bloqueio":
            dt, m = rng.choice(datas_pool), rng.choice(medicos_raw)
            s = rng.randrange(480, 900, 30)
            e = s + rng.choice([30, 60])
            mk = norm_key(m)
            conflita = any(c["dt"] == dt and c["mk"] == mk and s < c["e"] and c["s"] < e for c in oraculo_consultas.values())
            if conflita:
                with pytest.raises(ConflitoAgendaError):
                    ag.adicionar_bloqueio(m, fmt(s), fmt(e), data=dt)
            else:
                ag.adicionar_bloqueio(m, fmt(s), fmt(e), data=dt)
                oraculo_bloqueios.append((dt, mk, s, e))
        elif op == "remarcar" and oraculo_consultas:
            cid = rng.choice(list(oraculo_consultas.keys()))
            c = oraculo_consultas[cid]
            nova_dt = rng.choice([None, *datas_pool])
            dt_alvo = c["dt"] if nova_dt is None else nova_dt
            s = rng.randrange(460, 960, 10)
            nova_dur = rng.choice([None, 20, 30, 50])
            dur = c["dur"] if nova_dur is None else nova_dur
            if pode(dt_alvo, c["mk"], c["pk"], s, s + dur, c["urg"], ignore=cid):
                res = ag.remarcar(cid, fmt(s), nova_dur, nova_data=nova_dt)
                assert res["id"] == cid and res["data"] == dt_alvo and res["inicio"] == fmt(s)
                c["dt"], c["s"], c["e"], c["dur"] = dt_alvo, s, s + dur, dur
            else:
                with pytest.raises(ConflitoAgendaError):
                    ag.remarcar(cid, fmt(s), nova_dur, nova_data=nova_dt)
        elif op == "cancelar" and oraculo_consultas:
            cid = rng.choice(list(oraculo_consultas.keys()))
            ag.cancelar(cid)
            del oraculo_consultas[cid]

    assert len(ag.listar_consultas()) == len(oraculo_consultas)
    for dt in datas_pool:
        for m in ("Dra. Ana", "Dr. José", "Dr. Élvis"):
            for urg in (False, True):
                for pac in (None, "P1", "P2"):
                    esperado = [
                        fmt(t)
                        for t in range(inicio_exp, fim_exp - 30 + 1, 20)
                        if pode(dt, norm_key(m), norm_key(pac) if pac else None, t, t + 30, urg)
                    ]
                    assert ag.horarios_disponiveis(m, 30, 20, urgencia=urg, paciente=pac, data=dt) == esperado


def test_integracao_desempenho_indexacao_em_subprocesso():
    script = """
import time
from agenda_clinica import AgendaClinica

t0 = time.perf_counter()
ag = AgendaClinica("08:00", "18:00", intervalo_higienizacao_min=10)
for d in range(1, 31):
    dt = f"2026-05-{d:02d}"
    for m in range(60):
        med = f"Dr. Med{m:03d}"
        ag.adicionar_bloqueio(med, "12:00", "13:00", data=dt)
        for slot_h in (8, 10, 14, 16):
            ag.agendar(med, f"Pac_{m}_{slot_h}", f"{slot_h:02d}:00", 30, data=dt)

total_slots = 0
for d in range(1, 31):
    dt = f"2026-05-{d:02d}"
    for m in range(10):
        slots = ag.horarios_disponiveis(f"Dr. Med{m:03d}", 30, passo_min=15, paciente=f"Pac_{m}_8", data=dt)
        total_slots += len(slots)

elapsed = time.perf_counter() - t0
assert total_slots > 0
print(f"{elapsed:.4f}")
"""
    env = dict(os.environ)
    env["PYTHONPATH"] = os.getcwd()
    proc = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        timeout=20.0,
        env=env,
        check=False,
    )
    assert proc.returncode == 0, f"Subprocesso falhou: {proc.stderr}"
    elapsed = float(proc.stdout.strip())
    assert elapsed < 10.0, f"Tempo excessivo ({elapsed:.3f}s): provável varredura linear sem índice"
