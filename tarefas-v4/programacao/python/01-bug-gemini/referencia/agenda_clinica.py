import re

_HHMM_RE = re.compile(r"^(\d{2}):(\d{2})$")


class ConflitoAgendaError(ValueError):
    """Levantada quando um agendamento viola expediente, bloqueio ou conflito."""


def _para_min(hhmm: str) -> int:
    if not isinstance(hhmm, str):
        raise ValueError("Horário deve ser string HH:MM")
    m = _HHMM_RE.match(hhmm)
    if not m:
        raise ValueError(f"Formato de horário inválido: {hhmm}")
    horas, minutos = int(m.group(1)), int(m.group(2))
    if horas == 24 and minutos == 0:
        return 1440
    if not (0 <= horas <= 23 and 0 <= minutos <= 59):
        raise ValueError(f"Horário fora da faixa: {hhmm}")
    return horas * 60 + minutos


def _para_hhmm(minutos: int) -> str:
    return f"{minutos // 60:02d}:{minutos % 60:02d}"


def _validar_nome(valor: str, campo: str) -> str:
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError(f"{campo} deve ser string não vazia")
    return valor


def _validar_int(valor: int, campo: str, minimo: int) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int) or valor < minimo:
        raise ValueError(f"{campo} deve ser inteiro >= {minimo}")
    return valor


class AgendaClinica:
    def __init__(
        self,
        inicio_expediente: str = "08:00",
        fim_expediente: str = "18:00",
        intervalo_higienizacao_min: int = 10,
    ) -> None:
        self._inicio_exp = _para_min(inicio_expediente)
        self._fim_exp = _para_min(fim_expediente)
        if self._inicio_exp >= self._fim_exp:
            raise ValueError("inicio_expediente deve ser anterior a fim_expediente")
        self._buffer = _validar_int(intervalo_higienizacao_min, "intervalo_higienizacao_min", 0)
        self._bloqueios: dict[str, list[tuple[int, int]]] = {}
        self._consultas: dict[str, dict] = {}
        self._seq = 0

    def adicionar_bloqueio(self, medico: str, inicio: str, fim: str) -> None:
        _validar_nome(medico, "medico")
        s = _para_min(inicio)
        e = _para_min(fim)
        if s >= e:
            raise ValueError("Início do bloqueio deve ser anterior ao fim")
        self._bloqueios.setdefault(medico, []).append((s, e))

    def _medico_tem_conflito(self, medico: str, s: int, e: int) -> bool:
        for b_ini, b_fim in self._bloqueios.get(medico, []):
            if s < b_fim and b_ini < e:
                return True
        for c in self._consultas.values():
            if c["medico"] == medico:
                if s < c["fim_min"] + self._buffer and c["inicio_min"] < e + self._buffer:
                    return True
        return False

    def _paciente_tem_conflito(self, paciente: str, s: int, e: int) -> bool:
        for c in self._consultas.values():
            if c["paciente"] == paciente:
                if s < c["fim_min"] and c["inicio_min"] < e:
                    return True
        return False

    def agendar(self, medico: str, paciente: str, inicio: str, duracao_min: int) -> str:
        _validar_nome(medico, "medico")
        _validar_nome(paciente, "paciente")
        dur = _validar_int(duracao_min, "duracao_min", 1)
        s = _para_min(inicio)
        e = s + dur

        if s < self._inicio_exp or e > self._fim_exp:
            raise ConflitoAgendaError("Consulta fora do horário de expediente")
        if self._medico_tem_conflito(medico, s, e):
            raise ConflitoAgendaError("Médico indisponível no horário solicitado")
        if self._paciente_tem_conflito(paciente, s, e):
            raise ConflitoAgendaError("Paciente já possui consulta nesse horário")

        self._seq += 1
        cid = f"C{self._seq:04d}"
        self._consultas[cid] = {
            "id": cid,
            "medico": medico,
            "paciente": paciente,
            "inicio": _para_hhmm(s),
            "fim": _para_hhmm(e),
            "inicio_min": s,
            "fim_min": e,
            "duracao_min": dur,
        }
        return cid

    def cancelar(self, consulta_id: str) -> None:
        if consulta_id not in self._consultas:
            raise KeyError(f"Consulta não encontrada: {consulta_id}")
        del self._consultas[consulta_id]

    def horarios_disponiveis(self, medico: str, duracao_min: int, passo_min: int = 15) -> list[str]:
        _validar_nome(medico, "medico")
        dur = _validar_int(duracao_min, "duracao_min", 1)
        passo = _validar_int(passo_min, "passo_min", 1)
        livres: list[str] = []
        t = self._inicio_exp
        while t + dur <= self._fim_exp:
            if not self._medico_tem_conflito(medico, t, t + dur):
                livres.append(_para_hhmm(t))
            t += passo
        return livres

    def listar_consultas(self, medico: str | None = None) -> list[dict]:
        itens = [
            c for c in self._consultas.values()
            if medico is None or c["medico"] == medico
        ]
        itens.sort(key=lambda c: (c["inicio_min"], c["medico"], c["id"]))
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
