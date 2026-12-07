from consultas import ConflitoAgendaError, RepositorioConsultas
from horarios import (
    gerar_datas_mensais, gerar_slots, normalizar_chave_idempotencia,
    normalizar_nome, para_hhmm, para_minutos, validar_data,
)

_CAMPOS_PUBLICOS = ("id", "data", "medico", "paciente", "inicio", "fim", "duracao_min", "urgencia")

def _int_min(valor: int, campo: str, minimo: int) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int) or valor < minimo:
        raise ValueError(f"{campo} deve ser inteiro >= {minimo}")
    return valor

def _exportar(c: dict) -> dict:
    return {k: c[k] for k in _CAMPOS_PUBLICOS}

def filtrar_e_ordenar_consultas(
    registros: list[dict], medico_key: str | None = None,
    data_inicio: str | None = None, data_fim: str | None = None,
) -> list[dict]:
    if medico_key is not None and medico_key != normalizar_nome(medico_key, "medico_key")[1]:
        raise ValueError("medico_key deve estar normalizado em NFC + casefold")
    d_ini = validar_data(data_inicio, "data_inicio") if data_inicio is not None else None
    d_fim = validar_data(data_fim, "data_fim") if data_fim is not None else None
    if d_ini is not None and d_fim is not None and d_ini > d_fim:
        raise ValueError("data_inicio não pode ser posterior a data_fim")
    itens = [
        c for c in registros
        if (medico_key is None or c["medico_key"] == medico_key) and (d_ini is None or c["data"] >= d_ini) and (d_fim is None or c["data"] < d_fim)
    ]
    itens.sort(key=lambda c: (c["data"], c["inicio_min"], not c["urgencia"], c["medico_key"], c["paciente_key"], c["id"]))
    return [_exportar(c) for c in itens]

class AgendaClinica:
    def __init__(self, inicio_expediente: str = "08:00", fim_expediente: str = "18:00", intervalo_higienizacao_min: int = 10) -> None:
        self._inicio_exp, self._fim_exp = para_minutos(inicio_expediente), para_minutos(fim_expediente)
        self._repo = RepositorioConsultas(self._inicio_exp, self._fim_exp, _int_min(intervalo_higienizacao_min, "intervalo_higienizacao_min", 0))
        self._idempotencia: dict[str, tuple[tuple, str | list[str]]] = {}

    def _buscar_idempotente(self, chave: str | None, payload: tuple) -> str | list[str] | None:
        if chave is None or chave not in self._idempotencia:
            return None
        payload_antigo, resultado = self._idempotencia[chave]
        if payload_antigo != payload:
            raise ConflitoAgendaError("chave_idempotencia reutilizada com payload divergente")
        return list(resultado) if isinstance(resultado, list) else resultado

    @staticmethod
    def _preparar(medico: str, paciente: str, inicio: str, duracao_min: int, urgencia: bool, chave_idempotencia: str | None):
        med, pac = normalizar_nome(medico, "medico"), normalizar_nome(paciente, "paciente")
        s, dur = para_minutos(inicio), _int_min(duracao_min, "duracao_min", 1)
        if not isinstance(urgencia, bool):
            raise ValueError("urgencia deve ser bool")
        base = {
            "medico": med[0], "medico_key": med[1], "paciente": pac[0],
            "paciente_key": pac[1], "inicio_min": s, "duracao_min": dur, "urgencia": urgencia,
        }
        return base, s, dur, urgencia, normalizar_chave_idempotencia(chave_idempotencia)

    def adicionar_bloqueio(self, medico: str, inicio: str, fim: str, data: str = "2000-01-01") -> None:
        _, med_key = normalizar_nome(medico, "medico")
        self._repo.adicionar_bloqueio(validar_data(data), med_key, para_minutos(inicio), para_minutos(fim))

    def agendar(
        self, medico: str, paciente: str, inicio: str, duracao_min: int,
        urgencia: bool = False, data: str = "2000-01-01", chave_idempotencia: str | None = None,
    ) -> str:
        base, s, dur, urg, chave = self._preparar(medico, paciente, inicio, duracao_min, urgencia, chave_idempotencia)
        d = validar_data(data)
        payload = ("agendar", base["medico_key"], base["paciente_key"], d, para_hhmm(s), dur, urg)
        if (previo := self._buscar_idempotente(chave, payload)) is not None:
            return str(previo)
        cid = self._repo.criar_consulta({"data": d, **base})["id"]
        if chave is not None:
            self._idempotencia[chave] = (payload, cid)
        return cid

    def agendar_recorrencia_mensal(
        self, medico: str, paciente: str, data_inicial: str, inicio: str,
        duracao_min: int, repeticoes: int, urgencia: bool = False, chave_idempotencia: str | None = None,
    ) -> list[str]:
        base, s, dur, urg, chave = self._preparar(medico, paciente, inicio, duracao_min, urgencia, chave_idempotencia)
        datas = gerar_datas_mensais(data_inicial, repeticoes)
        payload = ("recorrencia", base["medico_key"], base["paciente_key"], datas[0], para_hhmm(s), dur, len(datas), urg)
        if (previo := self._buscar_idempotente(chave, payload)) is not None:
            return list(previo)
        for d in datas:
            self._repo.validar_agendamento(d, base["medico_key"], base["paciente_key"], s, s + dur, urg)
        ids = [self._repo.criar_consulta({"data": d, **base})["id"] for d in datas]
        if chave is not None:
            self._idempotencia[chave] = (payload, list(ids))
        return ids

    def remarcar(
        self, consulta_id: str, novo_inicio: str, nova_duracao_min: int | None = None, nova_data: str | None = None
    ) -> dict:
        c = self._repo.obter_consulta(consulta_id)
        s = para_minutos(novo_inicio)
        dur = c["duracao_min"] if nova_duracao_min is None else _int_min(nova_duracao_min, "nova_duracao_min", 1)
        d = c["data"] if nova_data is None else validar_data(nova_data, "nova_data")
        return _exportar(self._repo.remarcar_consulta(consulta_id, d, s, dur))

    def cancelar(self, consulta_id: str) -> None:
        self._repo.cancelar_consulta(consulta_id)

    def horarios_disponiveis(
        self, medico: str, duracao_min: int, passo_min: int = 15,
        urgencia: bool = False, paciente: str | None = None, data: str = "2000-01-01",
    ) -> list[str]:
        _, med_key = normalizar_nome(medico, "medico")
        dur, passo = _int_min(duracao_min, "duracao_min", 1), _int_min(passo_min, "passo_min", 1)
        if not isinstance(urgencia, bool):
            raise ValueError("urgencia deve ser bool")
        pac_key = normalizar_nome(paciente, "paciente")[1] if paciente is not None else None
        d = validar_data(data)
        return [
            para_hhmm(t) for t in gerar_slots(self._inicio_exp, self._fim_exp, dur, passo)
            if not self._repo.tem_conflito_medico(d, med_key, t, t + dur, urgencia)
            and (pac_key is None or not self._repo.tem_conflito_paciente(d, pac_key, t, t + dur))
        ]

    def listar_consultas(
        self, medico: str | None = None, data_inicio: str | None = None, data_fim: str | None = None
    ) -> list[dict]:
        med_key = normalizar_nome(medico, "medico")[1] if medico is not None else None
        return filtrar_e_ordenar_consultas(self._repo.todas_consultas(), med_key, data_inicio, data_fim)
