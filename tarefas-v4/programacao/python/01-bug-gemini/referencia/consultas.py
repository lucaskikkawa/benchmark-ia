from horarios import intervalos_sobrepoem, normalizar_nome, para_hhmm, validar_data

_CAMPOS_REGISTRO = ("data", "medico", "medico_key", "paciente", "paciente_key", "inicio_min", "duracao_min", "urgencia")

class ConflitoAgendaError(ValueError):
    """Levantada quando uma operação viola expediente, bloqueio, conflito ou idempotência."""

def _int_faixa(valor: int, campo: str, minimo: int, maximo: int | None = None) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int) or valor < minimo or (maximo is not None and valor > maximo):
        raise ValueError(f"{campo} fora da faixa permitida")
    return valor

def _chave_norm(valor: str, campo: str) -> str:
    if valor != normalizar_nome(valor, campo)[1]:
        raise ValueError(f"{campo} deve estar normalizado em NFC + casefold")
    return valor

def _intervalo(s: int, e: int, max_fim: int | None = None) -> tuple[int, int]:
    ini, fim = _int_faixa(s, "inicio_min", 0, 1440 if max_fim else None), _int_faixa(e, "fim_min", 1, max_fim)
    if ini >= fim:
        raise ValueError("inicio_min deve ser menor que fim_min")
    return ini, fim

class RepositorioConsultas:
    def __init__(self, inicio_exp: int, fim_exp: int, buffer_min: int = 10) -> None:
        self._inicio_exp, self._fim_exp = _intervalo(inicio_exp, fim_exp, 1440)
        self._buffer = _int_faixa(buffer_min, "buffer_min", 0)
        self._bloqueios: dict[tuple[str, str], list[tuple[int, int]]] = {}
        self._consultas: dict[str, dict] = {}
        self._por_medico: dict[tuple[str, str], set[str]] = {}
        self._por_paciente: dict[tuple[str, str], set[str]] = {}
        self._seq = 0

    def _indexar(self, c: dict) -> None:
        self._consultas[c["id"]] = c
        self._por_medico.setdefault((c["data"], c["medico_key"]), set()).add(c["id"])
        self._por_paciente.setdefault((c["data"], c["paciente_key"]), set()).add(c["id"])

    def _desindexar(self, c: dict) -> None:
        for idx, campo in ((self._por_medico, "medico_key"), (self._por_paciente, "paciente_key")):
            chave = (c["data"], c[campo])
            if (grupo := idx.get(chave)) is not None:
                grupo.discard(c["id"])
                if not grupo:
                    del idx[chave]

    def adicionar_bloqueio(self, data: str, medico_key: str, inicio_min: int, fim_min: int) -> None:
        d, mk, (s, e) = validar_data(data), _chave_norm(medico_key, "medico_key"), _intervalo(inicio_min, fim_min, 1440)
        for cid in self._por_medico.get((d, mk), ()):
            if intervalos_sobrepoem(s, e, self._consultas[cid]["inicio_min"], self._consultas[cid]["fim_min"], 0):
                raise ConflitoAgendaError("Bloqueio sobrepõe consulta ativa do médico")
        self._bloqueios.setdefault((d, mk), []).append((s, e))

    def tem_conflito_medico(
        self, data: str, medico_key: str, inicio_min: int, fim_min: int, urgencia: bool = False, ignorar_id: str | None = None
    ) -> bool:
        d, mk, (s, e) = validar_data(data), _chave_norm(medico_key, "medico_key"), _intervalo(inicio_min, fim_min)
        if not isinstance(urgencia, bool):
            raise ValueError("urgencia deve ser bool")
        if any(intervalos_sobrepoem(s, e, bi, bf, 0) for bi, bf in self._bloqueios.get((d, mk), ())):
            return True
        return any(
            cid != ignorar_id and intervalos_sobrepoem(
                s, e, self._consultas[cid]["inicio_min"], self._consultas[cid]["fim_min"],
                0 if (urgencia or self._consultas[cid]["urgencia"]) else self._buffer,
            )
            for cid in self._por_medico.get((d, mk), ())
        )

    def tem_conflito_paciente(
        self, data: str, paciente_key: str, inicio_min: int, fim_min: int, ignorar_id: str | None = None
    ) -> bool:
        d, pk, (s, e) = validar_data(data), _chave_norm(paciente_key, "paciente_key"), _intervalo(inicio_min, fim_min)
        return any(
            cid != ignorar_id and intervalos_sobrepoem(s, e, self._consultas[cid]["inicio_min"], self._consultas[cid]["fim_min"], 0)
            for cid in self._por_paciente.get((d, pk), ())
        )

    def validar_agendamento(
        self, data: str, medico_key: str, paciente_key: str, inicio_min: int, fim_min: int,
        urgencia: bool = False, ignorar_id: str | None = None,
    ) -> None:
        d, mk, pk = validar_data(data), _chave_norm(medico_key, "medico_key"), _chave_norm(paciente_key, "paciente_key")
        s, e = _intervalo(inicio_min, fim_min)
        if not isinstance(urgencia, bool):
            raise ValueError("urgencia deve ser bool")
        if s < self._inicio_exp or e > self._fim_exp:
            raise ConflitoAgendaError("Consulta fora do horário de expediente")
        if self.tem_conflito_medico(d, mk, s, e, urgencia, ignorar_id=ignorar_id):
            raise ConflitoAgendaError("Médico indisponível no horário solicitado")
        if self.tem_conflito_paciente(d, pk, s, e, ignorar_id=ignorar_id):
            raise ConflitoAgendaError("Paciente já possui consulta nesse horário")

    def criar_consulta(self, registro: dict) -> dict:
        if not isinstance(registro, dict) or any(k not in registro for k in _CAMPOS_REGISTRO):
            raise ValueError("Registro intermediário de consulta incompleto")
        d = validar_data(registro["data"])
        mk, pk = _chave_norm(registro["medico_key"], "medico_key"), _chave_norm(registro["paciente_key"], "paciente_key")
        if normalizar_nome(registro["medico"], "medico") != (registro["medico"], mk) or normalizar_nome(registro["paciente"], "paciente") != (registro["paciente"], pk):
            raise ValueError("Nome de exibição incompatível com a chave normalizada")
        s, dur = _int_faixa(registro["inicio_min"], "inicio_min", 0, 1440), _int_faixa(registro["duracao_min"], "duracao_min", 1)
        if not isinstance(registro["urgencia"], bool):
            raise ValueError("urgencia deve ser bool")
        urg, e = registro["urgencia"], s + dur
        self.validar_agendamento(d, mk, pk, s, e, urg)
        self._seq += 1
        c = {
            "id": f"C{self._seq:04d}", "data": d, "medico": registro["medico"], "medico_key": mk,
            "paciente": registro["paciente"], "paciente_key": pk, "inicio": para_hhmm(s), "fim": para_hhmm(e),
            "inicio_min": s, "fim_min": e, "duracao_min": dur, "urgencia": urg,
        }
        self._indexar(c)
        return dict(c)

    def remarcar_consulta(self, consulta_id: str, nova_data: str, novo_inicio_min: int, nova_duracao_min: int) -> dict:
        c = self._consultas[consulta_id]
        d = validar_data(nova_data, "nova_data")
        s, dur = _int_faixa(novo_inicio_min, "novo_inicio_min", 0, 1440), _int_faixa(nova_duracao_min, "nova_duracao_min", 1)
        self.validar_agendamento(d, c["medico_key"], c["paciente_key"], s, s + dur, c["urgencia"], ignorar_id=consulta_id)
        if d != c["data"]:
            self._desindexar(c)
            c["data"] = d
            self._indexar(c)
        c.update(inicio=para_hhmm(s), fim=para_hhmm(s + dur), inicio_min=s, fim_min=s + dur, duracao_min=dur)
        return dict(c)

    def cancelar_consulta(self, consulta_id: str) -> dict:
        c = self._consultas.pop(consulta_id)
        self._desindexar(c)
        return dict(c)

    def obter_consulta(self, consulta_id: str) -> dict: return dict(self._consultas[consulta_id])
    def todas_consultas(self) -> list[dict]: return [dict(c) for c in self._consultas.values()]
