from consultas import ConflitoAgendaError, RepositorioConsultas
from horarios import (
    gerar_datas_mensais,
    gerar_slots,
    normalizar_chave_idempotencia,
    normalizar_nome,
    para_hhmm,
    para_minutos,
    validar_data,
)


def filtrar_e_ordenar_consultas(
    registros: list[dict],
    medico_key: str | None = None,
    data_inicio: str | None = None,
    data_fim: str | None = None,
) -> list[dict]:
    # BUG: usa data_fim inclusivo (<=), não rejeita data_inicio > data_fim,
    #      ordena ignorando urgência/desempate e expõe campos internos sem cópia
    itens = [
        c for c in registros
        if (medico_key is None or c["medico_key"] == medico_key)
        and (data_inicio is None or c["data"] >= data_inicio)
        and (data_fim is None or c["data"] <= data_fim)
    ]
    itens.sort(key=lambda c: (c["data"], c["inicio_min"]))
    return itens


class AgendaClinica:
    def __init__(
        self,
        inicio_expediente: str = "08:00",
        fim_expediente: str = "18:00",
        intervalo_higienizacao_min: int = 10,
    ) -> None:
        self._inicio_exp = para_minutos(inicio_expediente)
        self._fim_exp = para_minutos(fim_expediente)
        self._repo = RepositorioConsultas(self._inicio_exp, self._fim_exp, intervalo_higienizacao_min)
        self._idempotencia: dict[str, tuple[tuple, str | list[str]]] = {}

    def adicionar_bloqueio(
        self, medico: str, inicio: str, fim: str, data: str = "2000-01-01"
    ) -> None:
        _, med_key = normalizar_nome(medico, "medico")
        self._repo.adicionar_bloqueio(validar_data(data), med_key, para_minutos(inicio), para_minutos(fim))

    def agendar(
        self,
        medico: str,
        paciente: str,
        inicio: str,
        duracao_min: int,
        urgencia: bool = False,
        data: str = "2000-01-01",
        chave_idempotencia: str | None = None,
    ) -> str:
        med_norm, med_key = normalizar_nome(medico, "medico")
        pac_norm, pac_key = normalizar_nome(paciente, "paciente")
        s = para_minutos(inicio)
        d = validar_data(data)
        chave = normalizar_chave_idempotencia(chave_idempotencia)
        # BUG: valida conflito antes da idempotência e ignora divergência de payload
        self._repo.validar_agendamento(d, med_key, pac_key, s, s + duracao_min, urgencia)
        if chave is not None and chave in self._idempotencia:
            return str(self._idempotencia[chave][1])
        criado = self._repo.criar_consulta({
            "data": d,
            "medico": med_norm,
            "medico_key": med_key,
            "paciente": pac_norm,
            "paciente_key": pac_key,
            "inicio_min": s,
            "duracao_min": duracao_min,
            "urgencia": urgencia,
        })
        if chave is not None:
            self._idempotencia[chave] = (("agendar", med_key, pac_key, d, s, duracao_min, urgencia), criado["id"])
        return criado["id"]

    def agendar_recorrencia_mensal(
        self,
        medico: str,
        paciente: str,
        data_inicial: str,
        inicio: str,
        duracao_min: int,
        repeticoes: int,
        urgencia: bool = False,
        chave_idempotencia: str | None = None,
    ) -> list[str]:
        med_norm, med_key = normalizar_nome(medico, "medico")
        pac_norm, pac_key = normalizar_nome(paciente, "paciente")
        datas = gerar_datas_mensais(data_inicial, repeticoes)
        s = para_minutos(inicio)
        chave = normalizar_chave_idempotencia(chave_idempotencia)
        if chave is not None and chave in self._idempotencia:
            return self._idempotencia[chave][1]  # BUG: retorna referência mutável e não checa payload
        # BUG: não é atômica — cria ocorrências anteriores antes de falhar em uma posterior
        ids: list[str] = []
        for d in datas:
            criado = self._repo.criar_consulta({
                "data": d,
                "medico": med_norm,
                "medico_key": med_key,
                "paciente": pac_norm,
                "paciente_key": pac_key,
                "inicio_min": s,
                "duracao_min": duracao_min,
                "urgencia": urgencia,
            })
            ids.append(criado["id"])
        if chave is not None:
            self._idempotencia[chave] = (("agendar", med_key, pac_key, datas[0], s, duracao_min, urgencia), ids)
        return ids

    def remarcar(
        self,
        consulta_id: str,
        novo_inicio: str,
        nova_duracao_min: int | None = None,
        nova_data: str | None = None,
    ) -> dict:
        # BUG: valida novo_inicio antes de verificar existência da consulta (quebra precedência)
        s = para_minutos(novo_inicio)
        c = self._repo.obter_consulta(consulta_id)
        dur = c["duracao_min"] if nova_duracao_min is None else nova_duracao_min
        d = c["data"] if nova_data is None else validar_data(nova_data, "nova_data")
        return self._repo.remarcar_consulta(consulta_id, d, s, dur)

    def cancelar(self, consulta_id: str) -> None:
        self._repo.cancelar_consulta(consulta_id)

    def horarios_disponiveis(
        self,
        medico: str,
        duracao_min: int,
        passo_min: int = 15,
        urgencia: bool = False,
        paciente: str | None = None,
        data: str = "2000-01-01",
    ) -> list[str]:
        # BUG: ignora paciente e passa urgencia=False
        _, med_key = normalizar_nome(medico, "medico")
        d = validar_data(data)
        return [
            para_hhmm(t)
            for t in gerar_slots(self._inicio_exp, self._fim_exp, duracao_min, passo_min)
            if not self._repo.tem_conflito_medico(d, med_key, t, t + duracao_min, False)
        ]

    def listar_consultas(
        self,
        medico: str | None = None,
        data_inicio: str | None = None,
        data_fim: str | None = None,
    ) -> list[dict]:
        med_key = normalizar_nome(medico, "medico")[1] if medico is not None else None
        return filtrar_e_ordenar_consultas(self._repo.todas_consultas(), med_key, data_inicio, data_fim)
