import copy
import math
import time
from typing import Callable
from servidor_sensores import ErroConexao, RespostaHttp, ServidorSensores


class ErroApi(Exception):
    def __init__(self, mensagem: str, status_code: int | None = None) -> None:
        super().__init__(mensagem)
        self.status_code = status_code


def _obter_header(headers: dict[str, str], nome: str) -> str | None:
    alvo = nome.lower()
    for k, v in headers.items():
        if k.lower() == alvo:
            return v
    return None


def _parse_retry_after(headers: dict[str, str]) -> float | None:
    bruto = _obter_header(headers, "Retry-After")
    if bruto is None:
        return None
    try:
        valor = float(bruto)
    except ValueError:
        return None
    if not math.isfinite(valor) or valor < 0:
        return None
    return valor


class ColetorSensores:
    def __init__(
        self,
        servidor: ServidorSensores,
        token: str,
        *,
        renovar_token: Callable[[], str] | None = None,
        max_tentativas: int = 3,
        backoff_base: float = 0.1,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        if not isinstance(token, str) or not token.strip():
            raise ValueError("token deve ser string não vazia")
        if isinstance(max_tentativas, bool) or not isinstance(max_tentativas, int) or max_tentativas < 1:
            raise ValueError("max_tentativas deve ser inteiro >= 1")
        if (
            isinstance(backoff_base, bool)
            or not isinstance(backoff_base, (int, float))
            or not math.isfinite(backoff_base)
            or backoff_base <= 0
        ):
            raise ValueError("backoff_base deve ser número finito > 0")

        self._servidor = servidor
        self._token = token
        self._renovar_token = renovar_token
        self._max_tentativas = max_tentativas
        self._backoff_base = float(backoff_base)
        self._sleep_fn = sleep_fn
        self._cache_resumo: dict[str, tuple[str, dict]] = {}

    def _requisitar(
        self,
        metodo: str,
        rota: str,
        *,
        params: dict | None = None,
        headers_extras: dict[str, str] | None = None,
        aceitar_304: bool = False,
    ) -> RespostaHttp:
        tentativa = 1
        ja_renovou = False

        while True:
            headers = dict(headers_extras or {})
            headers["Authorization"] = f"Bearer {self._token}"

            try:
                resp = self._servidor.requisicao(metodo, rota, params=params, headers=headers)
            except ErroConexao as exc:
                if tentativa < self._max_tentativas:
                    self._sleep_fn(self._backoff_base * (2 ** (tentativa - 1)))
                    tentativa += 1
                    continue
                raise ErroApi(f"Falha de conexão após {tentativa} tentativas: {exc}", status_code=None) from exc

            status = resp.status
            if 200 <= status < 300:
                return resp
            if aceitar_304 and status == 304:
                return resp

            if status == 401:
                if self._renovar_token is not None and not ja_renovou:
                    novo_token = self._renovar_token()
                    if not isinstance(novo_token, str) or not novo_token.strip():
                        raise ErroApi("Token renovado inválido", status_code=401)
                    self._token = novo_token
                    ja_renovou = True
                    continue
                raise ErroApi("Não autorizado (401)", status_code=401)

            if status == 429 or 500 <= status <= 599:
                if tentativa < self._max_tentativas:
                    retry_after = _parse_retry_after(resp.headers) if status == 429 else None
                    delay = retry_after if retry_after is not None else self._backoff_base * (2 ** (tentativa - 1))
                    self._sleep_fn(delay)
                    tentativa += 1
                    continue
                raise ErroApi(f"Erro transitório HTTP {status} após {tentativa} tentativas", status_code=status)

            raise ErroApi(f"Erro HTTP {status}", status_code=status)

    def coletar_leituras(self, estacao_id: str, limite_por_pagina: int = 50) -> list[dict]:
        if not isinstance(estacao_id, str) or not estacao_id.strip():
            raise ValueError("estacao_id deve ser string não vazia")
        if isinstance(limite_por_pagina, bool) or not isinstance(limite_por_pagina, int) or limite_por_pagina < 1:
            raise ValueError("limite_por_pagina deve ser inteiro >= 1")

        leituras: list[dict] = []
        cursor: str | None = None
        cursores_vistos: set[str] = set()

        while True:
            params: dict = {"limite": limite_por_pagina}
            if cursor is not None:
                params["cursor"] = cursor
            resp = self._requisitar("GET", f"/estacoes/{estacao_id}/leituras", params=params)
            dados = resp.dados or {}
            itens = dados.get("itens", [])
            leituras.extend(itens)

            proximo = dados.get("proximo_cursor")
            if not proximo:
                break
            if proximo in cursores_vistos:
                raise ErroApi(f"Loop de paginação detectado no cursor '{proximo}'", status_code=None)
            cursores_vistos.add(proximo)
            cursor = proximo

        return leituras

    def obter_resumo_estacao(self, estacao_id: str) -> dict:
        if not isinstance(estacao_id, str) or not estacao_id.strip():
            raise ValueError("estacao_id deve ser string não vazia")

        headers_extras: dict[str, str] = {}
        em_cache = self._cache_resumo.get(estacao_id)
        if em_cache is not None:
            headers_extras["If-None-Match"] = em_cache[0]

        resp = self._requisitar(
            "GET",
            f"/estacoes/{estacao_id}/resumo",
            headers_extras=headers_extras,
            aceitar_304=True,
        )
        if resp.status == 304:
            if em_cache is None:
                raise ErroApi("304 recebido sem cache local", status_code=304)
            return copy.deepcopy(em_cache[1])

        dados = copy.deepcopy(resp.dados or {})
        etag = _obter_header(resp.headers, "ETag")
        if etag:
            self._cache_resumo[estacao_id] = (etag, copy.deepcopy(dados))
        return dados
