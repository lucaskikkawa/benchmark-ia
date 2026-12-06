import pytest
from agenda_clinica import AgendaClinica, ConflitoAgendaError


def test_agendamento_basico_e_listagem_ordenada():
    ag = AgendaClinica("08:00", "12:00", intervalo_higienizacao_min=10)
    c2 = ag.agendar("Dra. Ana", "João", "10:00", 30)
    c1 = ag.agendar("Dra. Ana", "Maria", "08:30", 30)
    lista = ag.listar_consultas("Dra. Ana")
    assert [c["id"] for c in lista] == [c1, c2]
    assert lista[0]["fim"] == "09:00"
    assert lista[1]["fim"] == "10:30"


def test_intervalos_adjacentes_sem_buffer_permitidos():
    ag = AgendaClinica("08:00", "12:00", intervalo_higienizacao_min=0)
    ag.agendar("Dr. João", "P1", "09:00", 30)
    ag.agendar("Dr. João", "P2", "09:30", 30)
    ag.agendar("Dr. João", "P3", "08:30", 30)
    assert len(ag.listar_consultas("Dr. João")) == 3


def test_buffer_higienizacao_simetrico_antes_e_depois():
    ag = AgendaClinica("08:00", "12:00", intervalo_higienizacao_min=15)
    ag.agendar("Dra. Ana", "P1", "10:00", 30)  # [10:00, 10:30)

    # Depois: 10:40 viola buffer de 15min (precisa >= 10:45)
    with pytest.raises(ConflitoAgendaError):
        ag.agendar("Dra. Ana", "P2", "10:40", 30)
    ag.agendar("Dra. Ana", "P2", "10:45", 30)

    # Antes: [09:20, 09:50) termina 10min antes de 10:00 -> viola buffer de 15min!
    with pytest.raises(ConflitoAgendaError):
        ag.agendar("Dra. Ana", "P3", "09:20", 30)
    # [09:15, 09:45) termina exatamente 15min antes de 10:00 -> permitido!
    ag.agendar("Dra. Ana", "P3", "09:15", 30)


def test_bloqueio_adjacente_permitido_e_sobreposto_rejeitado():
    ag = AgendaClinica("08:00", "18:00", intervalo_higienizacao_min=10)
    ag.adicionar_bloqueio("Dr. Rui", "12:00", "13:00")
    # Encostado antes e depois do almoço deve passar (buffer não se aplica a bloqueio)
    ag.agendar("Dr. Rui", "P1", "11:30", 30)
    ag.agendar("Dr. Rui", "P2", "13:00", 30)
    # Sobreposto ao almoço falha
    with pytest.raises(ConflitoAgendaError):
        ag.agendar("Dr. Rui", "P3", "11:45", 30)
    with pytest.raises(ConflitoAgendaError):
        ag.agendar("Dr. Rui", "P4", "12:30", 30)


def test_dupla_marcacao_paciente_com_medicos_diferentes():
    ag = AgendaClinica("08:00", "18:00", intervalo_higienizacao_min=10)
    ag.agendar("Dr. A", "Carlos", "09:00", 45)  # [09:00, 09:45)
    with pytest.raises(ConflitoAgendaError):
        ag.agendar("Dr. B", "Carlos", "09:30", 30)
    # Adjacente com outro médico é permitido para o paciente
    ag.agendar("Dr. B", "Carlos", "09:45", 30)
    assert len(ag.listar_consultas()) == 2


def test_limites_expediente_sem_exigir_buffer_no_fim():
    ag = AgendaClinica("08:00", "10:00", intervalo_higienizacao_min=15)
    # Consulta terminando exatamente às 10:00 é permitida
    ag.agendar("Dra. Bia", "P1", "09:30", 30)
    # Passando de 10:00 ou antes das 08:00 falha
    with pytest.raises(ConflitoAgendaError):
        ag.agendar("Dra. Bia", "P2", "07:45", 30)
    with pytest.raises(ConflitoAgendaError):
        ag.agendar("Dra. Bia", "P3", "09:35", 30)


def test_cancelar_libera_medico_e_paciente_e_erro_id_desconhecido():
    ag = AgendaClinica("08:00", "12:00", intervalo_higienizacao_min=10)
    cid = ag.agendar("Dr. A", "Lucas", "09:00", 30)
    ag.cancelar(cid)
    # Horário liberado para o médico e para o paciente
    ag.agendar("Dr. A", "Outro", "09:00", 30)
    ag.agendar("Dr. B", "Lucas", "09:00", 30)
    # Cancelar novamente ou id inexistente -> KeyError
    with pytest.raises(KeyError):
        ag.cancelar(cid)
    with pytest.raises(KeyError):
        ag.cancelar("INEXISTENTE")


def test_horarios_disponiveis_respeita_bloqueio_buffer_e_fim_expediente():
    ag = AgendaClinica("08:00", "11:00", intervalo_higienizacao_min=15)
    ag.adicionar_bloqueio("Dr. A", "09:00", "09:30")
    ag.agendar("Dr. A", "P1", "10:00", 30)  # [10:00, 10:30), com buffer ocupa [09:45, 10:45)
    # Duração 30 min, passo 15 min:
    # 08:00 [08:00,08:30) ok
    # 08:15 [08:15,08:45) ok
    # 08:30 [08:30,09:00) ok (encosta no bloqueio 09:00)
    # 08:45..09:15 sobrepõem bloqueio
    # 09:30 [09:30,10:00) viola buffer antes de 10:00 (precisa terminar <= 09:45)
    # 10:45 [10:45,11:15) passa de 11:00
    assert ag.horarios_disponiveis("Dr. A", duracao_min=30, passo_min=15) == [
        "08:00",
        "08:15",
        "08:30",
    ]


def test_horarios_disponiveis_com_espaco_exato_entre_bloqueio_e_consulta():
    ag = AgendaClinica("08:00", "12:00", intervalo_higienizacao_min=10)
    ag.adicionar_bloqueio("Dr. A", "08:00", "09:00")
    ag.agendar("Dr. A", "P1", "09:40", 30)  # [09:40, 10:10) -> precisa terminar <= 09:30
    # 09:00..09:30 cabe exatamente! Próximo depois de 10:10 + 10min = 10:20
    livres = ag.horarios_disponiveis("Dr. A", duracao_min=30, passo_min=20)
    assert "09:00" in livres
    assert "09:20" not in livres
    assert "10:20" in livres
    assert "11:40" not in livres  # 11:40+30 = 12:10 > 12:00


def test_multiplos_medicos_nao_interferem_nos_bloqueios():
    ag = AgendaClinica("08:00", "12:00", intervalo_higienizacao_min=10)
    ag.adicionar_bloqueio("Dr. A", "08:00", "12:00")
    assert ag.horarios_disponiveis("Dr. A", 30, 30) == []
    assert len(ag.horarios_disponiveis("Dr. B", 30, 30)) == 8


def test_listar_consultas_retorna_copias_isoladas():
    ag = AgendaClinica("08:00", "12:00")
    ag.agendar("Dr. A", "P1", "08:00", 30)
    lista = ag.listar_consultas()
    lista[0]["paciente"] = "MUTADO"
    assert ag.listar_consultas()[0]["paciente"] == "P1"


def test_passo_ancorado_no_expediente_com_fim_as_24_horas():
    ag = AgendaClinica("23:10", "24:00", intervalo_higienizacao_min=10)
    assert ag.horarios_disponiveis("Dra. Ana", 30, 20) == ["23:10", "23:30"]
    ag.agendar("Dra. Ana", "P1", "23:30", 30)
    assert ag.listar_consultas()[0]["fim"] == "24:00"


def test_validacoes_entradas_invalidas():
    with pytest.raises(ValueError):
        AgendaClinica("18:00", "08:00")
    with pytest.raises(ValueError):
        AgendaClinica("25:00", "26:00")
    with pytest.raises(ValueError):
        AgendaClinica("08:00", "18:00", intervalo_higienizacao_min=-5)
    with pytest.raises(ValueError):
        AgendaClinica("08:00", "18:00", intervalo_higienizacao_min=True)

    ag = AgendaClinica()
    with pytest.raises(ValueError):
        ag.adicionar_bloqueio("Dr. A", "12:00", "12:00")
    with pytest.raises(ValueError):
        ag.agendar("", "P1", "09:00", 30)
    with pytest.raises(ValueError):
        ag.agendar("Dr. A", "P1", "09:00", 0)
    with pytest.raises(ValueError):
        ag.agendar("Dr. A", "P1", "09:70", 30)
    with pytest.raises(ValueError):
        ag.horarios_disponiveis("Dr. A", 30, passo_min=0)
