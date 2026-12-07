from decimal import Decimal
from pathlib import Path
import random
import subprocess
import sys
import unicodedata
import pytest

from servidor_sensores import ErroConexao, RespostaHttp, ServidorSensores
from cliente_http import ClienteHttp, ContextoAuth, ErroApi
from normalizador import (
    ErroDadosLeitura,
    deduplicar_estacoes,
    normalizar_estacao_id,
    processar_leituras,
    validar_janela_utc,
    validar_timestamp_utc,
)
from agregador import resumir_leituras_decimal
from coletor_sensores import ColetorSensores, ErroApi as ErroApiReexportado

RAIZ = Path(__file__).resolve().parent.parent


# =============================================================================
# SECAO 1: TESTES DE INTEGRACAO (11 testes — 50,0%)
# Exercitam o pipeline completo via ColetorSensores + ServidorSensores
# =============================================================================


def test_integracao_paginacao_nfc_janela_utc_e_auth():
    assert ErroApiReexportado is ErroApi
    paginas = {
        None: {"itens": [{"id": 1}, {"id": 2}], "proximo_cursor": "c2"},
        "c2": {"itens": [{"id": 3}, {"id": 4}], "proximo_cursor": "c3"},
        "c3": {"itens": [{"id": 5}], "proximo_cursor": None},
    }
    est_nfd = unicodedata.normalize("NFD", "  Estação   Norte-01 ")
    est_nfc = unicodedata.normalize("NFC", "estação norte-01")

    def handler(metodo, rota, params, headers):
        assert metodo == "GET"
        assert rota == f"/estacoes/{est_nfc}/leituras"
        assert headers["Authorization"] == "Bearer tok-123"
        assert params["limite"] == 2
        assert params["desde"] == "2026-01-01T00:00:00Z"
        assert params["ate"] == "2026-01-31T23:59:59Z"
        return RespostaHttp(200, paginas[params.get("cursor")])

    srv = ServidorSensores(handler)
    col = ColetorSensores(srv, "tok-123", sleep_fn=lambda _: None)
    res = col.coletar_leituras(
        est_nfd, limite_por_pagina=2, desde=" 2026-01-01T00:00:00Z ", ate="2026-01-31T23:59:59Z"
    )
    assert res == [{"id": 1}, {"id": 2}, {"id": 3}, {"id": 4}, {"id": 5}]
    assert len(srv.historico) == 3
    assert "cursor" not in srv.historico[0]["params"]


def test_integracao_resumir_leituras_pipeline_completo_nfc_janela_dedup_decimal():
    itens = [
        {"id": "R1", "versao": 1, "timestamp": "2026-05-01T10:00:00Z", "valor": 100.0},
        # Exato == ate deve ser descartado ANTES da deduplicacao mesmo com versao maior
        {"id": "R1", "versao": 9, "timestamp": "2026-05-02T00:00:00Z", "valor": 999.0},
        {"id": " r1 ", "versao": 2, "timestamp": "2026-05-01T11:00:00Z", "valor": 1.015},
        {"id": "R2", "versao": 1, "timestamp": "2026-05-01T12:00:00Z", "valor": 1.035},
        {"id": "R3", "timestamp": "2026-05-01T13:00:00Z", "valor": None},
    ]
    srv = ServidorSensores(lambda m, r, p, h: RespostaHttp(200, {"itens": itens, "proximo_cursor": None}))
    col = ColetorSensores(srv, "tok", sleep_fn=lambda _: None)
    est_nfd = unicodedata.normalize("NFD", "Estação  Água")
    res = col.resumir_leituras(est_nfd, desde="2026-05-01T00:00:00Z", ate="2026-05-02T00:00:00Z")
    # Valores finais: [1.015, 1.035] -> soma=2.05, media=1.025 (HALF_UP=1.03), mediana=1.025 (HALF_EVEN=1.02)
    assert res == {
        "estacao_id": unicodedata.normalize("NFC", "estação água"),
        "total_leituras": 3,
        "leituras_validas": 2,
        "soma": 2.05,
        "media": 1.03,
        "mediana": 1.02,
        "minimo": 1.02,
        "maximo": 1.04,
    }


def test_integracao_conversao_erro_dados_leitura_para_erro_api():
    # ErroDadosLeitura vindo de normalizador (timestamp invalido em item) -> ErroApi(None)
    srv_ts = ServidorSensores(
        lambda *a: RespostaHttp(200, {"itens": [{"id": "x", "timestamp": "2025-02-29T00:00:00Z"}], "proximo_cursor": None})
    )
    with pytest.raises(ErroApi) as exc_ts:
        ColetorSensores(srv_ts, "tok", sleep_fn=lambda _: None).coletar_leituras("e1", desde="2025-02-01T00:00:00Z")
    assert exc_ts.value.status_code is None

    # ErroDadosLeitura vindo de agregador (valor invalido) -> ErroApi(None)
    for bad in [True, float("nan"), "12.3"]:
        srv_val = ServidorSensores(
            lambda *a, b=bad: RespostaHttp(200, {"itens": [{"id": "1", "valor": b}], "proximo_cursor": None})
        )
        with pytest.raises(ErroApi) as exc_val:
            ColetorSensores(srv_val, "tok", sleep_fn=lambda _: None).resumir_leituras("E1")
        assert exc_val.value.status_code is None


def test_integracao_retry_backoff_retry_after_e_erro_conexao():
    esperas = []
    chamadas = 0

    def handler(metodo, rota, params, headers):
        nonlocal chamadas
        chamadas += 1
        if chamadas == 1:
            return RespostaHttp(429, headers={"retry-after": "1.2"})
        if chamadas == 2:
            return RespostaHttp(503, headers={"Retry-After": "0.5"})
        if chamadas == 3:
            return RespostaHttp(502, headers={"Retry-After": "0.01"})  # 502 ignora Retry-After
        if chamadas == 4:
            raise ErroConexao("reset")
        return RespostaHttp(200, {"itens": [{"ok": True}], "proximo_cursor": None})

    srv = ServidorSensores(handler)
    col = ColetorSensores(srv, "tok", max_tentativas=5, backoff_base=0.2, sleep_fn=esperas.append)
    assert col.coletar_leituras("E1") == [{"ok": True}]
    assert esperas == [1.2, 0.5, 0.8, 1.6]

    # Esgotamento por ErroConexao -> status_code=None
    srv_err = ServidorSensores(lambda *a: (_ for _ in ()).throw(ErroConexao("down")))
    with pytest.raises(ErroApi) as exc:
        ColetorSensores(srv_err, "tok", max_tentativas=2, backoff_base=0.1, sleep_fn=lambda _: None).obter_resumo_estacao("e1")
    assert exc.value.status_code is None
    assert len(srv_err.historico) == 2


def test_integracao_auth_401_renovacao_unica_paginacao_e_persistencia():
    renovacoes = 0

    def renovar():
        nonlocal renovacoes
        renovacoes += 1
        return f"tok-{renovacoes}"

    def handler_pag(metodo, rota, params, headers):
        if params.get("cursor") is None:
            if headers["Authorization"] == "Bearer tok-0":
                return RespostaHttp(401)
            return RespostaHttp(200, {"itens": [{"id": 1}], "proximo_cursor": "c2"})
        return RespostaHttp(401)

    srv = ServidorSensores(handler_pag)
    col = ColetorSensores(srv, "tok-0", renovar_token=renovar, sleep_fn=lambda _: None)
    with pytest.raises(ErroApi) as exc:
        col.coletar_leituras("E1")
    assert exc.value.status_code == 401
    assert renovacoes == 1
    assert len(srv.historico) == 3

    # Nova chamada usa o token renovado ("tok-1")
    def handler_ok(metodo, rota, params, headers):
        assert headers["Authorization"] == "Bearer tok-1"
        return RespostaHttp(200, {"ok": True})

    srv._handler = handler_ok
    assert col.obter_resumo_estacao("E1") == {"ok": True}


def test_integracao_cache_etag_304_isolamento_e_invalidacao_sem_etag():
    fase = 1

    def handler(metodo, rota, params, headers):
        inm = headers.get("If-None-Match")
        est = rota.split("/")[2]
        if est == "sem_cache_304":
            return RespostaHttp(304)
        if fase == 1:
            if inm == '"v1"':
                return RespostaHttp(304)
            return RespostaHttp(200, {"est": est, "alertas": ["vento"]}, headers={"etag": ' "v1" '})
        if fase == 2:
            return RespostaHttp(200, {"est": est, "alertas": ["chuva"]}, headers={})
        return RespostaHttp(200, {"est": est, "alertas": []}, headers={"ETag": '"v3"'})

    srv = ServidorSensores(handler)
    col = ColetorSensores(srv, "tok", sleep_fn=lambda _: None)

    est_nfd = unicodedata.normalize("NFD", "  Estação  Á ")
    est_nfc = unicodedata.normalize("NFC", "estação á")
    r1 = col.obter_resumo_estacao(est_nfd)
    assert r1 == {"est": est_nfc, "alertas": ["vento"]}
    r1["alertas"].append("mutado")

    r2 = col.obter_resumo_estacao(est_nfc)
    assert r2 == {"est": est_nfc, "alertas": ["vento"]}
    assert srv.historico[1]["headers"]["If-None-Match"] == '"v1"'

    fase = 2
    assert col.obter_resumo_estacao(est_nfc) == {"est": est_nfc, "alertas": ["chuva"]}

    fase = 3
    assert col.obter_resumo_estacao(est_nfc) == {"est": est_nfc, "alertas": []}
    assert "If-None-Match" not in srv.historico[3]["headers"]

    with pytest.raises(ErroApi) as exc304:
        col.obter_resumo_estacao("sem_cache_304")
    assert exc304.value.status_code == 304


def test_integracao_cache_atomicidade_em_falha_e_payload_invalido():
    estado = {"modo": "ok"}

    def handler(metodo, rota, params, headers):
        if estado["modo"] == "ok":
            if headers.get("If-None-Match") == '"v1"':
                return RespostaHttp(304)
            return RespostaHttp(200, {"v": 1}, headers={"ETag": '"v1"'})
        if estado["modo"] == "erro_500":
            return RespostaHttp(500)
        return RespostaHttp(200, ["nao-e-dict"], headers={"ETag": '"v2"'})

    srv = ServidorSensores(handler)
    col = ColetorSensores(srv, "tok", max_tentativas=2, sleep_fn=lambda _: None)
    assert col.obter_resumo_estacao("E1") == {"v": 1}

    estado["modo"] = "erro_500"
    with pytest.raises(ErroApi) as e500:
        col.obter_resumo_estacao("E1")
    assert e500.value.status_code == 500

    estado["modo"] = "payload_ruim"
    with pytest.raises(ErroApi) as ebad:
        col.obter_resumo_estacao("E1")
    assert ebad.value.status_code is None

    # Cache anterior permanece intacto e atende via 304
    estado["modo"] = "ok"
    assert col.obter_resumo_estacao("E1") == {"v": 1}
    assert srv.historico[-1]["headers"]["If-None-Match"] == '"v1"'


def test_integracao_lote_dedup_ignorar_erros_e_propagacao_401_403():
    renovacoes = 0

    def renovar():
        nonlocal renovacoes
        renovacoes += 1
        return f"tok-{renovacoes}"

    def handler(metodo, rota, params, headers):
        est = rota.split("/")[2]
        if est == "falta":
            return RespostaHttp(404)
        if est == "quebra":
            return RespostaHttp(503)
        if est == "proibido":
            return RespostaHttp(403)
        if est == "expirou":
            return RespostaHttp(401)
        if est == "e1" and headers["Authorization"] == "Bearer tok-0":
            return RespostaHttp(401)
        return RespostaHttp(200, {"est": est}, headers={"ETag": f'"{est}"'})

    srv = ServidorSensores(handler)
    col = ColetorSensores(srv, "tok-0", renovar_token=renovar, max_tentativas=2, sleep_fn=lambda _: None)

    with pytest.raises(ValueError):
        col.coletar_resumos_em_lote(["E1", "E2/bad"])
    assert len(srv.historico) == 0

    res = col.coletar_resumos_em_lote([" E1 ", "FALTA", "e1", "QUEBRA", "E2"], ignorar_erros=True)
    assert res == {"e1": {"est": "e1"}, "e2": {"est": "e2"}}
    assert renovacoes == 1

    with pytest.raises(ErroApi) as exc403:
        col.coletar_resumos_em_lote(["E1", "PROIBIDO"], ignorar_erros=True)
    assert exc403.value.status_code == 403

    with pytest.raises(ErroApi) as exc401:
        col.coletar_resumos_em_lote(["E1", "EXPIROU"], ignorar_erros=True)
    assert exc401.value.status_code == 401


def test_integracao_lote_transacional_rollback_cache_e_combinacao_invalida():
    versao = {"e1": 1}

    def handler(metodo, rota, params, headers):
        est = rota.split("/")[2]
        if est == "falha":
            return RespostaHttp(500)
        v = versao.get(est, 1)
        etag = f'"{est}-v{v}"'
        if headers.get("If-None-Match") == etag:
            return RespostaHttp(304)
        return RespostaHttp(200, {"est": est, "v": v}, headers={"ETag": etag})

    srv = ServidorSensores(handler)
    col = ColetorSensores(srv, "tok", max_tentativas=1, sleep_fn=lambda _: None)

    with pytest.raises(ValueError):
        col.coletar_resumos_em_lote(["e1"], ignorar_erros=True, transacional=True)
    assert len(srv.historico) == 0

    assert col.obter_resumo_estacao("e1") == {"est": "e1", "v": 1}

    versao["e1"] = 2
    with pytest.raises(ErroApi) as exc:
        col.coletar_resumos_em_lote(["e1", "e2", "falha"], transacional=True)
    assert exc.value.status_code == 500

    # Rollback total: e2 nao ficou no cache e e1 voltou para '"e1-v1"'
    col.obter_resumo_estacao("e2")
    assert "If-None-Match" not in srv.historico[-1]["headers"]
    versao["e1"] = 1
    col.obter_resumo_estacao("e1")
    assert srv.historico[-1]["headers"]["If-None-Match"] == '"e1-v1"'


def test_integracao_precedencia_validacao_zero_calls_e_metricas_unificadas():
    chamadas = 0

    def handler(metodo, rota, params, headers):
        nonlocal chamadas
        chamadas += 1
        if chamadas == 1:
            return RespostaHttp(401)
        if chamadas == 2:
            return RespostaHttp(503)
        if chamadas == 3:
            return RespostaHttp(200, {"ok": 1}, headers={"ETag": '"v1"'})
        if headers.get("If-None-Match") == '"v1"':
            return RespostaHttp(304)
        return RespostaHttp(200, {"ok": 2})

    srv = ServidorSensores(handler)
    col = ColetorSensores(srv, "t0", renovar_token=lambda: "t1", max_tentativas=3, sleep_fn=lambda _: None)

    for fn in [
        lambda: col.coletar_leituras("  "),
        lambda: col.coletar_leituras("E1/sub"),
        lambda: col.coletar_leituras("E1", limite_por_pagina=0),
        lambda: col.coletar_leituras("E1", limite_por_pagina=True),
        lambda: col.coletar_leituras("E1", max_paginas=0),
        lambda: col.coletar_leituras("E1", desde="2025-02-29T00:00:00Z"),
        lambda: col.coletar_leituras("E1", desde="2026-02-01T00:00:00Z", ate="2026-02-01T00:00:00Z"),
        lambda: col.obter_resumo_estacao(""),
        lambda: col.coletar_resumos_em_lote("E1"),
    ]:
        with pytest.raises(ValueError):
            fn()
    assert len(srv.historico) == 0
    assert col.obter_metricas() == {"requisicoes": 0, "retentativas": 0, "renovacoes_token": 0, "cache_hits_304": 0}

    assert col.obter_resumo_estacao("E1") == {"ok": 1}
    assert col.obter_resumo_estacao("E1") == {"ok": 1}
    m = col.obter_metricas()
    assert m == {"requisicoes": 4, "retentativas": 1, "renovacoes_token": 1, "cache_hits_304": 1}
    m["requisicoes"] = 999
    assert col.obter_metricas()["requisicoes"] == 4


def test_integracao_escala_linear_subprocesso_e_invariantes_seed_fixa():
    script = """
import sys, time
sys.path.insert(0, %r)
from servidor_sensores import RespostaHttp, ServidorSensores
from coletor_sensores import ColetorSensores

srv1 = ServidorSensores(lambda m, r, p, h: RespostaHttp(200, {"est": r.split("/")[2]}, headers={"ETag": f'"{r.split("/")[2]}"'}))
col1 = ColetorSensores(srv1, "tok", sleep_fn=lambda _: None)
estacoes = [f"EST-{i:05d}" for i in range(10000)] + [f"est-{i:05d}" for i in range(3000)]

t0 = time.perf_counter()
res_lote = col1.coletar_resumos_em_lote(estacoes)
assert len(res_lote) == 10000

itens_pag = [
    {"id": f"L-{i %% 5000}", "versao": i // 5000, "timestamp": "2026-05-01T10:00:00Z", "valor": 1.25}
    for i in range(15000)
]
srv2 = ServidorSensores(lambda m, r, p, h: RespostaHttp(200, {"itens": itens_pag, "proximo_cursor": None}))
col2 = ColetorSensores(srv2, "tok", sleep_fn=lambda _: None)
res_leit = col2.coletar_leituras("e1", deduplicar=True)
assert len(res_leit) == 5000
assert all(x["versao"] == 2 for x in res_leit)
dt = time.perf_counter() - t0
assert dt < 10.0, f"Tempo excessivo: {dt:.2f}s"
""" % (str(RAIZ),)

    proc = subprocess.run([sys.executable, "-c", script], capture_output=True, encoding="utf-8", timeout=25)
    assert proc.returncode == 0, f"Falha escala:\nstdout={proc.stdout}\nstderr={proc.stderr}"

    rng = random.Random(202609)
    esperas: list[float] = []
    versoes = {f"e{i}": 1 for i in range(5)}

    def handler(metodo, rota, params, headers):
        est = rota.split("/")[2]
        r = rng.random()
        if r < 0.15:
            raise ErroConexao("flaky")
        if r < 0.25:
            return RespostaHttp(429, headers={"Retry-After": "0.2"})
        etag = f'"{est}-v{versoes[est]}"'
        if headers.get("If-None-Match") == etag:
            return RespostaHttp(304)
        return RespostaHttp(200, {"est": est, "v": versoes[est]}, headers={"ETag": etag})

    srv = ServidorSensores(handler)
    col = ColetorSensores(srv, "tok", max_tentativas=6, backoff_base=0.1, sleep_fn=esperas.append)
    for _ in range(30):
        if rng.random() < 0.2:
            versoes[f"e{rng.randint(0, 4)}"] += 1
        est = f"E{rng.randint(0, 4)}"
        assert col.obter_resumo_estacao(est) == {"est": est.lower(), "v": versoes[est.lower()]}

    m = col.obter_metricas()
    assert m["requisicoes"] == len(srv.historico)
    assert m["retentativas"] == len(esperas)
    assert m["cache_hits_304"] > 0


# =============================================================================
# SECAO 2: TESTES POR ETAPA COM ENTRADAS FIXAS (11 testes — 50,0%)
# Cada modulo testado isoladamente, sem depender da saida de outro modulo
# =============================================================================


# --- Etapa 1: cliente_http.py (4 testes) ---


def test_etapa_cliente_http_validacoes_construtor_e_erros_definitivos():
    srv = ServidorSensores(lambda *a: RespostaHttp(404))
    for kwargs in [
        {"token": ""},
        {"token": "   "},
        {"max_tentativas": 0},
        {"max_tentativas": True},
        {"backoff_base": 0},
        {"backoff_base": False},
        {"backoff_base": float("inf")},
    ]:
        tok = kwargs.pop("token", "tok")
        with pytest.raises(ValueError):
            ClienteHttp(srv, tok, **kwargs)

    esperas = []
    cli = ClienteHttp(srv, "tok", max_tentativas=4, sleep_fn=esperas.append)
    for code in (400, 403, 404, 422, 304):
        srv._handler = lambda *a, c=code: RespostaHttp(c)
        with pytest.raises(ErroApi) as exc:
            cli.requisitar("GET", "/x", aceitar_304=False)
        assert exc.value.status_code == code
    assert esperas == []

    srv._handler = lambda *a: RespostaHttp(304)
    assert cli.requisitar("GET", "/x", aceitar_304=True).status == 304


def test_etapa_cliente_http_retry_backoff_retry_after_e_metricas():
    esperas = []
    seq = iter([
        RespostaHttp(429, headers={"retry-after": "0"}),
        RespostaHttp(503, headers={"Retry-After": "invalido"}),
        RespostaHttp(502, headers={"Retry-After": "99"}),
        RespostaHttp(200, {"ok": True}),
    ])
    srv = ServidorSensores(lambda *a: next(seq))
    cli = ClienteHttp(srv, "tok", max_tentativas=5, backoff_base=0.25, sleep_fn=esperas.append)
    resp = cli.requisitar("GET", "/teste", headers_extras={"X-Trace": "1"})
    assert resp.status == 200
    assert esperas == [0.0, 0.5, 1.0]
    assert srv.historico[0]["headers"] == {"X-Trace": "1", "Authorization": "Bearer tok"}
    m = cli.obter_metricas()
    assert m == {"requisicoes": 4, "retentativas": 3, "renovacoes_token": 0}
    m["requisicoes"] = 0
    assert cli.obter_metricas()["requisicoes"] == 4


def test_etapa_cliente_http_auth_401_contexto_compartilhado_e_falhas():
    renovacoes = 0

    def renovar():
        nonlocal renovacoes
        renovacoes += 1
        return f"novo-{renovacoes}"

    def handler(metodo, rota, params, headers):
        if rota == "/p1" and headers["Authorization"] == "Bearer velho":
            return RespostaHttp(401)
        if rota == "/p2":
            return RespostaHttp(401)
        return RespostaHttp(200, {"ok": True})

    srv = ServidorSensores(handler)
    cli = ClienteHttp(srv, "velho", renovar_token=renovar, sleep_fn=lambda _: None)
    ctx = ContextoAuth()
    assert cli.requisitar("GET", "/p1", contexto_auth=ctx).status == 200
    assert ctx.ja_renovou is True
    # Segundo 401 no mesmo ContextoAuth NAO pode renovar novamente
    with pytest.raises(ErroApi) as exc:
        cli.requisitar("GET", "/p2", contexto_auth=ctx)
    assert exc.value.status_code == 401
    assert renovacoes == 1
    assert cli.obter_metricas()["renovacoes_token"] == 1

    # Falha ou retorno vazio em renovar_token preserva o token anterior
    modo = {"ok": False}
    srv2 = ServidorSensores(
        lambda m, r, p, h: RespostaHttp(200, {"h": h["Authorization"]}) if modo["ok"] else RespostaHttp(401)
    )
    cli2 = ClienteHttp(srv2, "orig", renovar_token=lambda: "   ", sleep_fn=lambda _: None)
    with pytest.raises(ErroApi) as exc2:
        cli2.requisitar("GET", "/x")
    assert exc2.value.status_code == 401
    modo["ok"] = True
    assert cli2.requisitar("GET", "/x").dados == {"h": "Bearer orig"}


def test_etapa_cliente_http_coletar_paginado_protecoes_e_contratos():
    paginas = {
        None: {"itens": [{"id": 1}], "proximo_cursor": "c2"},
        "c2": {"itens": [{"id": 2}], "proximo_cursor": "c3"},
        "c3": {"itens": [{"id": 3}], "proximo_cursor": ""},
    }
    srv = ServidorSensores(lambda m, r, p, h: RespostaHttp(200, paginas[p.get("cursor")]))
    cli = ClienteHttp(srv, "tok", sleep_fn=lambda _: None)

    for bad_call in [
        lambda: cli.coletar_paginado("sem-barra"),
        lambda: cli.coletar_paginado("/ok", max_paginas=0),
        lambda: cli.coletar_paginado("/ok", max_paginas=True),
    ]:
        with pytest.raises(ValueError):
            bad_call()
    assert len(srv.historico) == 0

    params_orig = {"limite": 1}
    assert cli.coletar_paginado("/estacoes/e1/leituras", params_base=params_orig, max_paginas=3) == [
        {"id": 1}, {"id": 2}, {"id": 3}
    ]
    assert params_orig == {"limite": 1}

    # Exceder max_paginas -> ErroApi(None)
    with pytest.raises(ErroApi) as exc_max:
        cli.coletar_paginado("/estacoes/e1/leituras", max_paginas=2)
    assert exc_max.value.status_code is None

    # Loop de cursor -> ErroApi(None)
    srv_loop = ServidorSensores(
        lambda m, r, p, h: RespostaHttp(200, {"itens": [], "proximo_cursor": "c1" if p.get("cursor") != "c1" else "c1"})
    )
    with pytest.raises(ErroApi) as exc_loop:
        ClienteHttp(srv_loop, "tok", sleep_fn=lambda _: None).coletar_paginado("/x")
    assert exc_loop.value.status_code is None

    # Payload invalido -> ErroApi(None) sem retentar
    srv_bad = ServidorSensores(lambda *a: RespostaHttp(200, {"itens": "nao-lista"}))
    with pytest.raises(ErroApi) as exc_bad:
        ClienteHttp(srv_bad, "tok", max_tentativas=3, sleep_fn=lambda _: None).coletar_paginado("/x")
    assert exc_bad.value.status_code is None
    assert len(srv_bad.historico) == 1


# --- Etapa 2: normalizador.py (4 testes) ---


def test_etapa_normalizador_estacao_id_nfc_e_deduplicar_estacoes():
    nfd = unicodedata.normalize("NFD", "  Estação   Norte ")
    nfc = unicodedata.normalize("NFC", "estação norte")
    assert normalizar_estacao_id(nfd) == nfc

    for invalido in ["", "   ", "a/b", 123, None]:
        with pytest.raises(ValueError):
            normalizar_estacao_id(invalido)  # type: ignore[arg-type]

    assert deduplicar_estacoes([nfd, " SUL ", nfc, "sul", "Leste"]) == [nfc, "sul", "leste"]
    with pytest.raises(ValueError):
        deduplicar_estacoes("e1")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        deduplicar_estacoes(["e1", "e2/invalida"])


def test_etapa_normalizador_timestamps_utc_bissexto_e_janela():
    assert validar_timestamp_utc(" 2024-02-29T23:59:59Z ") == "2024-02-29T23:59:59Z"
    for ruim in [
        "2025-02-29T00:00:00Z",
        "2026-04-31T12:00:00Z",
        "2026-01-01",
        "2026-01-01T00:00:00+00:00",
        "2026-01-01T00:00:00.123Z",
        123,
    ]:
        with pytest.raises(ValueError):
            validar_timestamp_utc(ruim)  # type: ignore[arg-type]

    assert validar_janela_utc("2024-02-29T00:00:00Z", "2024-03-01T00:00:00Z") == (
        "2024-02-29T00:00:00Z",
        "2024-03-01T00:00:00Z",
    )
    with pytest.raises(ValueError):
        validar_janela_utc("2026-02-01T00:00:00Z", "2026-02-01T00:00:00Z")
    with pytest.raises(ValueError):
        validar_janela_utc("2026-02-02T00:00:00Z", "2026-02-01T00:00:00Z")

    itens = [
        {"id": "antes", "timestamp": "2024-02-28T23:59:59Z"},
        {"id": "inicio", "timestamp": "2024-02-29T00:00:00Z"},
        {"id": "meio", "timestamp": "2024-02-29T23:59:59Z"},
        {"id": "fim", "timestamp": "2024-03-01T00:00:00Z"},
        {"id": "sem_ts"},
        {"id": "ts_none", "timestamp": None},
    ]
    res = processar_leituras(itens, desde="2024-02-29T00:00:00Z", ate="2024-03-01T00:00:00Z")
    assert [it["id"] for it in res] == ["inicio", "meio", "sem_ts", "ts_none"]


def test_etapa_normalizador_dedup_id_composta_e_sem_chave():
    id_nfd = unicodedata.normalize("NFD", "  Leitura   Ação ")
    id_nfc = unicodedata.normalize("NFC", "leitura ação")
    s_nfd = unicodedata.normalize("NFD", " Temp  Água ")
    s_nfc = unicodedata.normalize("NFC", "temp água")

    itens = [
        {"id": id_nfd, "versao": 2, "v": 10},
        {"v": 99},
        {"sensor": s_nfd, "timestamp": "2026-05-01T10:00:00Z", "versao": 2, "v": 20},
        {"id": None, "v": 100},
        {"id": id_nfc, "versao": 1, "v": 200},
        {"sensor": s_nfc, "timestamp": "2026-05-01T10:00:00Z", "versao": 1, "v": 21},
        {"sensor": s_nfc, "timestamp": "2026-05-01T10:05:00Z", "v": 22},
        {"id": None, "v": 101},
    ]
    assert len(processar_leituras(itens, deduplicar=False)) == 8
    res = processar_leituras(itens, deduplicar=True)
    assert [it["v"] for it in res] == [10, 99, 20, 100, 22, 101]


def test_etapa_normalizador_dedup_desempate_multichave_e_erro_dados():
    itens = [
        {"id": "A", "versao": 1, "timestamp": "2026-05-01T12:00:00Z", "tag": "a_v1"},
        {"id": "B", "versao": 2, "timestamp": "2026-05-01T10:00:00Z", "tag": "b_t10"},
        {"id": "C", "versao": True, "timestamp": "2026-05-01T10:00:00Z", "tag": "c_bool"},  # bool -> versao 0
        {"id": " a ", "versao": 2, "timestamp": "2026-05-01T09:00:00Z", "tag": "a_v2"},
        {"id": "B", "versao": 2, "timestamp": "2026-05-01T11:00:00Z", "tag": "b_t11"},
        {"id": "B", "versao": 2, "timestamp": "2026-05-01T10:30:00Z", "tag": "b_t1030"},
        {"id": "C", "versao": 0, "timestamp": "2026-05-01T10:00:00Z", "tag": "c_idx6"},
    ]
    res = processar_leituras(itens, deduplicar=True)
    assert [it["tag"] for it in res] == ["a_v2", "b_t11", "c_idx6"]

    with pytest.raises(ErroDadosLeitura):
        processar_leituras("nao-lista")  # type: ignore[arg-type]
    with pytest.raises(ErroDadosLeitura):
        processar_leituras(["nao-dict"])  # type: ignore[list-item]
    with pytest.raises(ErroDadosLeitura):
        processar_leituras([{"id": "1", "timestamp": "2025-02-29T00:00:00Z"}], desde="2025-01-01T00:00:00Z")


# --- Etapa 3: agregador.py (3 testes) ---


def test_etapa_agregador_decimal_half_up_vs_mediana_half_even_e_vazio():
    # Par: [1.00, 1.05] -> media=1.025 (HALF_UP=1.03), mediana=1.025 (HALF_EVEN=1.02)
    res_par = resumir_leituras_decimal(
        "est-01", [{"valor": 1.0}, {"valor": Decimal("1.05")}, {"valor": None}, {"id": "sem_valor"}]
    )
    assert res_par == {
        "estacao_id": "est-01",
        "total_leituras": 4,
        "leituras_validas": 2,
        "soma": 2.05,
        "media": 1.03,
        "mediana": 1.02,
        "minimo": 1.0,
        "maximo": 1.05,
    }

    # Impar: [1.005, 1.035, 2.005] -> mediana exata 1.035 (HALF_EVEN -> 1.04)
    res_impar = resumir_leituras_decimal("est-02", [{"valor": 2.005}, {"valor": 1.005}, {"valor": 1.035}])
    assert res_impar["mediana"] == 1.04
    assert res_impar["minimo"] == 1.01
    assert res_impar["maximo"] == 2.01

    # Sem leituras validas
    assert resumir_leituras_decimal("e1", [{"valor": None}]) == {
        "estacao_id": "e1",
        "total_leituras": 1,
        "leituras_validas": 0,
        "soma": 0.0,
        "media": None,
        "mediana": None,
        "minimo": None,
        "maximo": None,
    }


def test_etapa_agregador_contrato_juncao_exige_estacao_normalizada():
    # Contrato de juncao: agregador EXIGE estacao_id ja normalizado por normalizador
    nfd = unicodedata.normalize("NFD", "estação")
    for nao_norm in ["Est-01", " est-01 ", "est  01", nfd, "", "a/b", 123]:
        with pytest.raises(ValueError):
            resumir_leituras_decimal(nao_norm, [{"valor": 1.0}])  # type: ignore[arg-type]

    with pytest.raises(ValueError):
        resumir_leituras_decimal("est-01", "nao-lista")  # type: ignore[arg-type]


def test_etapa_agregador_rejeita_dados_invalidos_com_erro_dados():
    for itens_ruins in [
        ["nao-dict"],
        [{"valor": True}],
        [{"valor": "10.5"}],
        [{"valor": float("nan")}],
        [{"valor": float("inf")}],
        [{"valor": Decimal("NaN")}],
    ]:
        with pytest.raises(ErroDadosLeitura):
            resumir_leituras_decimal("e1", itens_ruins)  # type: ignore[arg-type]
