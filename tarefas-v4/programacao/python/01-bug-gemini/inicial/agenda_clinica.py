class ConflitoAgendaError(ValueError):
    """Levantada quando um agendamento viola expediente, bloqueio ou conflito."""


def _para_min(hhmm: str) -> int:
    partes = hhmm.split(":")
    return int(partes[0]) * 60 + int(partes[1])


def _para_hhmm(minutos: int) -> str:
    return f"{minutos // 60:02d}:{minutos % 60:02d}"


class AgendaClinica:
    def __init__(
        self,
        inicio_expediente: str = "08:00",
        fim_expediente: str = "18:00",
        intervalo_higienizacao_min: int = 10,
    ) -> None:
        self._inicio_exp = _para_min(inicio_expediente)
        self._fim_exp = _para_min(fim_expediente)
        self._buffer = intervalo_higienizacao_min
        self._bloqueios: dict[str, list[tuple[int, int]]] = {}
        self._consultas: list[dict] = []
        self._seq = 0

    def adicionar_bloqueio(self, medico: str, inicio: str, fim: str) -> None:
        self._bloqueios.setdefault(medico, []).append((_para_min(inicio), _para_min(fim)))

    def agendar(self, medico: str, paciente: str, inicio: str, duracao_min: int) -> str:
        s = _para_min(inicio)
        e = s + duracao_min
        if s < self._inicio_exp or e > self._fim_exp:
            raise ConflitoAgendaError("Fora do expediente")

        # BUG 1: usa <= em vez de < (bloqueia intervalos apenas adjacentes)
        for b_ini, b_fim in self._bloqueios.get(medico, []):
            if s <= b_fim and b_ini <= e:
                raise ConflitoAgendaError("Conflito com bloqueio")

        # BUG 2: só checa buffer depois de consultas existentes, não antes;
        #        e usa <= tratando adjacentes como conflito quando buffer=0;
        # BUG 3: não verifica dupla marcação do paciente com outro médico
        for c in self._consultas:
            if c["medico"] == medico:
                if s <= c["fim_min"] + self._buffer and c["inicio_min"] <= e:
                    raise ConflitoAgendaError("Conflito com outra consulta do médico")

        self._seq += 1
        cid = f"C{self._seq:04d}"
        self._consultas.append({
            "id": cid,
            "medico": medico,
            "paciente": paciente,
            "inicio": inicio,
            "fim": _para_hhmm(e),
            "inicio_min": s,
            "fim_min": e,
            "duracao_min": duracao_min,
        })
        return cid

    def cancelar(self, consulta_id: str) -> None:
        # BUG 4: não levanta KeyError e pode falhar ao remover
        for i, c in enumerate(self._consultas):
            if c["id"] == consulta_id:
                del self._consultas[i]
                return

    def horarios_disponiveis(self, medico: str, duracao_min: int, passo_min: int = 15) -> list[str]:
        # BUG 5: ignora bloqueios e permite t + duracao_min > fim_expediente
        livres = []
        t = self._inicio_exp
        while t <= self._fim_exp:
            fim = t + duracao_min
            conflito = False
            for c in self._consultas:
                if c["medico"] == medico and t < c["fim_min"] + self._buffer and c["inicio_min"] < fim:
                    conflito = True
                    break
            if not conflito:
                livres.append(_para_hhmm(t))
            t += passo_min
        return livres

    def listar_consultas(self, medico: str | None = None) -> list[dict]:
        itens = [c for c in self._consultas if medico is None or c["medico"] == medico]
        return [
            {
                "id": c["id"],
                "medico": c["medico"],
                "paciente": c["paciente"],
                "inicio": c["inicio"],
                "fim": c["fim"],
                "duracao_min": c["duracao_min"],
            }
            for c in itens
        ]
