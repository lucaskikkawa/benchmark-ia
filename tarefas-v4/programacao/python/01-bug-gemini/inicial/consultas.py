from horarios import intervalos_sobrepoem, para_hhmm, validar_data


class ConflitoAgendaError(ValueError):
    """Levantada quando uma operação viola expediente, bloqueio, conflito ou idempotência."""


class RepositorioConsultas:
    def __init__(self, inicio_exp: int, fim_exp: int, buffer_min: int = 10) -> None:
        if inicio_exp >= fim_exp or buffer_min < 0:
            raise ValueError("Parâmetros inválidos")
        self._inicio_exp = inicio_exp
        self._fim_exp = fim_exp
        self._buffer = buffer_min
        self._bloqueios: dict[tuple[str, str], list[tuple[int, int]]] = {}
        self._consultas: dict[str, dict] = {}
        self._seq = 0

    def adicionar_bloqueio(self, data: str, medico_key: str, inicio_min: int, fim_min: int) -> None:
        # BUG: não exige medico_key normalizado nem verifica conflito com consultas ativas
        if inicio_min >= fim_min:
            raise ValueError("Início do bloqueio deve ser anterior ao fim")
        self._bloqueios.setdefault((validar_data(data), medico_key), []).append((inicio_min, fim_min))

    def tem_conflito_medico(
        self,
        data: str,
        medico_key: str,
        inicio_min: int,
        fim_min: int,
        urgencia: bool = False,
        ignorar_id: str | None = None,
    ) -> bool:
        # BUG: ignora urgencia (sempre usa self._buffer) e faz varredura linear global
        for b_ini, b_fim in self._bloqueios.get((data, medico_key), ()):
            if intervalos_sobrepoem(inicio_min, fim_min, b_ini, b_fim, 0):
                return True
        for cid, c in self._consultas.items():
            if cid == ignorar_id:
                continue
            if c["data"] == data and c["medico_key"] == medico_key:
                if intervalos_sobrepoem(inicio_min, fim_min, c["inicio_min"], c["fim_min"], self._buffer):
                    return True
        return False

    def tem_conflito_paciente(
        self,
        data: str,
        paciente_key: str,
        inicio_min: int,
        fim_min: int,
        ignorar_id: str | None = None,
    ) -> bool:
        # BUG: não filtra pela mesma data e faz varredura linear global
        for cid, c in self._consultas.items():
            if cid == ignorar_id:
                continue
            if c["paciente_key"] == paciente_key:
                if intervalos_sobrepoem(inicio_min, fim_min, c["inicio_min"], c["fim_min"], 0):
                    return True
        return False

    def validar_agendamento(
        self,
        data: str,
        medico_key: str,
        paciente_key: str,
        inicio_min: int,
        fim_min: int,
        urgencia: bool = False,
        ignorar_id: str | None = None,
    ) -> None:
        # BUG: não valida contrato de chaves normalizadas nem tipos antes de ConflitoAgendaError
        if inicio_min < self._inicio_exp or fim_min > self._fim_exp:
            raise ConflitoAgendaError("Consulta fora do expediente")
        if self.tem_conflito_medico(data, medico_key, inicio_min, fim_min, urgencia, ignorar_id=ignorar_id):
            raise ConflitoAgendaError("Médico indisponível")
        if self.tem_conflito_paciente(data, paciente_key, inicio_min, fim_min, ignorar_id=ignorar_id):
            raise ConflitoAgendaError("Paciente indisponível")

    def criar_consulta(self, registro: dict) -> dict:
        # BUG: não valida contrato intermediário nem retorna cópia defensiva
        s = registro["inicio_min"]
        dur = registro["duracao_min"]
        e = s + dur
        self.validar_agendamento(
            registro["data"], registro["medico_key"], registro["paciente_key"], s, e, registro["urgencia"]
        )
        self._seq += 1
        cid = f"C{self._seq:04d}"
        c = {
            "id": cid,
            "data": registro["data"],
            "medico": registro["medico"],
            "medico_key": registro["medico_key"],
            "paciente": registro["paciente"],
            "paciente_key": registro["paciente_key"],
            "inicio": para_hhmm(s),
            "fim": para_hhmm(e),
            "inicio_min": s,
            "fim_min": e,
            "duracao_min": dur,
            "urgencia": registro["urgencia"],
        }
        self._consultas[cid] = c
        return c

    def remarcar_consulta(
        self, consulta_id: str, nova_data: str, novo_inicio_min: int, nova_duracao_min: int
    ) -> dict:
        # BUG: valida nova_data antes de checar KeyError, não é atômica e gera novo ID
        d = validar_data(nova_data, "nova_data")
        if consulta_id not in self._consultas:
            raise KeyError(consulta_id)
        antiga = self._consultas.pop(consulta_id)
        return self.criar_consulta({
            "data": d,
            "medico": antiga["medico"],
            "medico_key": antiga["medico_key"],
            "paciente": antiga["paciente"],
            "paciente_key": antiga["paciente_key"],
            "inicio_min": novo_inicio_min,
            "duracao_min": nova_duracao_min,
            "urgencia": antiga["urgencia"],
        })

    def cancelar_consulta(self, consulta_id: str) -> dict:
        # BUG: não levanta KeyError quando consulta_id não existe
        return self._consultas.pop(consulta_id, {})

    def obter_consulta(self, consulta_id: str) -> dict:
        return self._consultas[consulta_id]

    def todas_consultas(self) -> list[dict]:
        return list(self._consultas.values())
