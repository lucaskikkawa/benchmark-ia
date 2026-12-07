from dataclasses import dataclass
import math
import time
from typing import Callable
from servidor_sensores import ErroConexao, RespostaHttp, ServidorSensores


class ErroApi(Exception):
    def __init__(self, mensagem: str, status_code: int | None = None) -> None:
        super().__init__(mensagem)
        self.status_code = status_code


@dataclass
class ContextoAuth:
    ja_renovou: bool = False


def obter_header(headers: dict[str, str] | None, nome: str) -> str | None:
    alvo = nome.lower()
    return next((v for k, v in (headers or {}).items() if k.lower() == alvo), None)


def validar_int_pos(valor, nome: str) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int) or valor < 1:
        raise ValueError(f"{nome} deve ser inteiro >= 1")
    return valor


def _parse_retry_after(headers: dict[str, str] | None) -> float | None:
    try:
        valor = float(obter_header(headers, "Retry-After"))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return valor if math.isfinite(valor) and valor >= 0 else None


class ClienteHttp:
    def __init__(
        self, servidor: ServidorSensores, token: str, *, renovar_token: Callable[[], str] | None = None,
        max_tentativas: int = 3, backoff_base: float = 0.1, sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        if not isinstance(token, str) or not token.strip():
            raise ValueError("token deve ser string não vazia")
        self._max_tentativas = validar_int_pos(max_tentativas, "max_tentativas")
        if isinstance(backoff_base, bool) or not isinstance(backoff_base, (int, float)) or not math.isfinite(backoff_base) or backoff_base <= 0:
            raise ValueError("backoff_base deve ser número finito > 0")
        self._backoff_base = float(backoff_base)
        self._servidor, self._token, self._renovar_token, self._sleep_fn = servidor, token, renovar_token, sleep_fn
        self._metricas = {"requisicoes": 0, "retentativas": 0, "renovacoes_token": 0}

    def obter_metricas(self) -> dict[str, int]:
        return dict(self._metricas)

    def requisitar(
        self, metodo: str, rota: str, *, params: dict | None = None, headers_extras: dict[str, str] | None = None,
        aceitar_304: bool = False, contexto_auth: ContextoAuth | None = None,
    ) -> RespostaHttp:
        tentativa, ctx = 1, contexto_auth or ContextoAuth()
        while True:
            headers = {**(headers_extras or {}), "Authorization": f"Bearer {self._token}"}
            self._metricas["requisicoes"] += 1
            retry_after: float | None = None
            try:
                resp = self._servidor.requisicao(metodo, rota, params=params, headers=headers)
            except ErroConexao as exc:
                if tentativa >= self._max_tentativas:
                    raise ErroApi(f"Falha de conexão: {exc}", status_code=None) from exc
            else:
                if 200 <= resp.status < 300 or (aceitar_304 and resp.status == 304):
                    return resp
                if resp.status == 401 and self._renovar_token is not None and not ctx.ja_renovou:
                    ctx.ja_renovou = True
                    self._metricas["renovacoes_token"] += 1
                    try:
                        novo = self._renovar_token()
                    except Exception as exc:
                        raise ErroApi(f"Falha ao renovar token: {exc}", status_code=401) from exc
                    if not isinstance(novo, str) or not novo.strip():
                        raise ErroApi("Token renovado inválido", status_code=401)
                    self._token = novo
                    continue
                if not ((resp.status == 429 or 500 <= resp.status <= 599) and tentativa < self._max_tentativas):
                    raise ErroApi(f"Erro HTTP {resp.status}", status_code=resp.status)
                retry_after = _parse_retry_after(resp.headers) if resp.status in (429, 503) else None
            self._sleep_fn(retry_after if retry_after is not None else self._backoff_base * (2 ** (tentativa - 1)))
            self._metricas["retentativas"] += 1
            tentativa += 1

    def coletar_paginado(
        self, rota: str, *, params_base: dict | None = None,
        max_paginas: int | None = None, contexto_auth: ContextoAuth | None = None,
    ) -> list[dict]:
        if not isinstance(rota, str) or not rota.startswith("/"):
            raise ValueError("rota deve iniciar com '/'")
        max_pag = validar_int_pos(max_paginas, "max_paginas") if max_paginas is not None else None
        ctx = contexto_auth or ContextoAuth()
        itens_totais, cursor, vistos, paginas = [], None, set(), 0
        while True:
            params = {**(params_base or {}), **({"cursor": cursor} if cursor is not None else {})}
            dados = self.requisitar("GET", rota, params=params, contexto_auth=ctx).dados
            paginas += 1
            if not isinstance(dados, dict) or not isinstance(dados.get("itens"), list):
                raise ErroApi("Payload paginado inválido", status_code=None)
            itens_totais.extend(dados["itens"])
            proximo = dados.get("proximo_cursor")
            if not proximo:
                return itens_totais
            if proximo in vistos or (max_pag is not None and paginas >= max_pag):
                raise ErroApi("Paginação interrompida por loop ou limite de páginas", status_code=None)
            vistos.add(proximo)
            cursor = proximo
