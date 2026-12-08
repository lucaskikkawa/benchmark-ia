from dataclasses import dataclass, field
from typing import Callable


class ErroConexao(Exception):
    """Simula falha transitória de rede/conexão."""


@dataclass
class RespostaHttp:
    status: int
    dados: dict | None = None
    headers: dict[str, str] = field(default_factory=dict)


class ServidorSensores:
    """Servidor HTTP em memória configurável para testes sem rede."""

    def __init__(self, handler: Callable[[str, str, dict, dict], RespostaHttp]) -> None:
        self._handler = handler
        self.historico: list[dict] = []

    def requisicao(
        self,
        metodo: str,
        rota: str,
        *,
        params: dict | None = None,
        headers: dict[str, str] | None = None,
    ) -> RespostaHttp:
        p = dict(params or {})
        h = dict(headers or {})
        self.historico.append({"metodo": metodo, "rota": rota, "params": p, "headers": h})
        return self._handler(metodo, rota, p, h)
