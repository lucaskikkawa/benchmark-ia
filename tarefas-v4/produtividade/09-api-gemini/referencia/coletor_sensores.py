import copy
import time
from typing import Callable
from agregador import resumir_leituras_decimal
from cliente_http import ClienteHttp, ContextoAuth, ErroApi, obter_header, validar_int_pos
from normalizador import ErroDadosLeitura, deduplicar_estacoes, normalizar_estacao_id, processar_leituras, validar_janela_utc
from servidor_sensores import ServidorSensores


class ColetorSensores:
    def __init__(
        self, servidor: ServidorSensores, token: str, *, renovar_token: Callable[[], str] | None = None,
        max_tentativas: int = 3, backoff_base: float = 0.1, sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self._cliente = ClienteHttp(servidor, token, renovar_token=renovar_token, max_tentativas=max_tentativas, backoff_base=backoff_base, sleep_fn=sleep_fn)
        self._cache_resumo: dict[str, tuple[str, dict]] = {}
        self._cache_hits_304 = 0

    def obter_metricas(self) -> dict[str, int]:
        return {**self._cliente.obter_metricas(), "cache_hits_304": self._cache_hits_304}

    def coletar_leituras(
        self, estacao_id: str, limite_por_pagina: int = 50, *,
        desde: str | None = None, ate: str | None = None, deduplicar: bool = False, max_paginas: int | None = None,
    ) -> list[dict]:
        est_id, limite = normalizar_estacao_id(estacao_id), validar_int_pos(limite_por_pagina, "limite_por_pagina")
        desde_n, ate_n = validar_janela_utc(desde, ate)
        params = {"limite": limite, **({"desde": desde_n} if desde_n else {}), **({"ate": ate_n} if ate_n else {})}
        brutos = self._cliente.coletar_paginado(f"/estacoes/{est_id}/leituras", params_base=params, max_paginas=max_paginas)
        try:
            return processar_leituras(brutos, desde=desde_n, ate=ate_n, deduplicar=deduplicar)
        except ErroDadosLeitura as exc:
            raise ErroApi(str(exc), status_code=None) from exc

    def resumir_leituras(
        self, estacao_id: str, limite_por_pagina: int = 50, *,
        desde: str | None = None, ate: str | None = None, deduplicar: bool = True, max_paginas: int | None = None,
    ) -> dict:
        est_id = normalizar_estacao_id(estacao_id)
        leituras = self.coletar_leituras(est_id, limite_por_pagina, desde=desde, ate=ate, deduplicar=deduplicar, max_paginas=max_paginas)
        try:
            return resumir_leituras_decimal(est_id, leituras)
        except ErroDadosLeitura as exc:
            raise ErroApi(str(exc), status_code=None) from exc

    def _obter_resumo_interno(self, est_id: str, ctx: ContextoAuth) -> dict:
        em_cache = self._cache_resumo.get(est_id)
        headers = {"If-None-Match": em_cache[0]} if em_cache is not None else {}
        resp = self._cliente.requisitar("GET", f"/estacoes/{est_id}/resumo", headers_extras=headers, aceitar_304=True, contexto_auth=ctx)
        if resp.status == 304:
            if em_cache is None:
                raise ErroApi("304 recebido sem cache local", status_code=304)
            self._cache_hits_304 += 1
            return copy.deepcopy(em_cache[1])
        if not isinstance(resp.dados, dict):
            raise ErroApi("Payload de resumo inválido", status_code=None)
        dados = copy.deepcopy(resp.dados)
        etag = (obter_header(resp.headers, "ETag") or "").strip()
        if etag:
            self._cache_resumo[est_id] = (etag, copy.deepcopy(dados))
        else:
            self._cache_resumo.pop(est_id, None)
        return dados

    def obter_resumo_estacao(self, estacao_id: str) -> dict:
        return self._obter_resumo_interno(normalizar_estacao_id(estacao_id), ContextoAuth())

    def coletar_resumos_em_lote(
        self, estacoes: list[str], *, ignorar_erros: bool = False, transacional: bool = False,
    ) -> dict[str, dict]:
        if transacional and ignorar_erros:
            raise ValueError("transacional e ignorar_erros não podem ser ambos True")
        unicas = deduplicar_estacoes(estacoes)
        snapshot = copy.deepcopy(self._cache_resumo) if transacional else None
        resultado, ctx = {}, ContextoAuth()
        try:
            for est_id in unicas:
                try:
                    resultado[est_id] = self._obter_resumo_interno(est_id, ctx)
                except ErroApi as exc:
                    if not ignorar_erros or exc.status_code in (401, 403):
                        raise
        except ErroApi:
            if snapshot is not None:
                self._cache_resumo = snapshot
            raise
        return resultado
