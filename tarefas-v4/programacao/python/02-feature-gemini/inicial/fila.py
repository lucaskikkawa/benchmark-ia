from collections.abc import Callable
from layout import normalizar_texto


class FilaEspera:
    """Versão inicial com fila FIFO simples sem prioridade, pulos ou idempotência."""

    def __init__(self, max_preferenciais_consecutivos: int = 2) -> None:
        if (
            isinstance(max_preferenciais_consecutivos, bool)
            or not isinstance(max_preferenciais_consecutivos, int)
            or max_preferenciais_consecutivos < 1
        ):
            raise ValueError("max_preferenciais_consecutivos deve ser inteiro >= 1")
        self._max_pref = max_preferenciais_consecutivos
        self._fila: list[dict] = []
        self._seq = 0

    def entrar(self, cliente: str, pessoas: int) -> str:
        cli = normalizar_texto(cliente, "cliente")
        if isinstance(pessoas, bool) or not isinstance(pessoas, int) or pessoas < 1:
            raise ValueError("pessoas deve ser inteiro >= 1")
        self._seq += 1
        tid = f"T{self._seq:04d}"
        self._fila.append({"ticket_id": tid, "cliente": cli, "pessoas": pessoas})
        return tid

    def desistir(self, ticket_id: str) -> None:
        for i, item in enumerate(self._fila):
            if item["ticket_id"] == ticket_id:
                del self._fila[i]
                return
        raise KeyError(f"Ticket não encontrado na fila: {ticket_id}")

    def listar(self) -> list[dict]:
        return [dict(item) for item in self._fila]

    def selecionar_proximo(
        self, buscador: Callable[[int, str | None], list[str] | None]
    ) -> dict | None:
        for i, item in enumerate(self._fila):
            mesas = buscador(item["pessoas"], None)
            if mesas is not None:
                chamado = self._fila.pop(i)
                return {**chamado, "mesas": list(mesas)}
        return None
