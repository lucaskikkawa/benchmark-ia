import pytest
from servidor_sensores import ErroConexao, RespostaHttp, ServidorSensores
from coletor_sensores import ColetorSensores, ErroApi


def test_paginacao_multiplas_paginas_e_auth_header():
    paginas = {
        None: {"itens": [{"id": 1}, {"id": 2}], "proximo_cursor": "c2"},
        "c2": {"itens": [{"id": 3}, {"id": 4}], "proximo_cursor": "c3"},
        "c3": {"itens": [{"id": 5}], "proximo_cursor": None},
    }

    def handler(metodo, rota, params, headers):
        assert metodo == "GET"
        assert rota == "/estacoes/EST-01/leituras"
        assert headers["Authorization"] == "Bearer tok-123"
        assert params["limite"] == 2
        return RespostaHttp(200, paginas[params.get("cursor")])

    srv = ServidorSensores(handler)
    col = ColetorSensores(srv, "tok-123", sleep_fn=lambda _: None)
    assert col.coletar_leituras("EST-01", limite_por_pagina=2) == [
        {"id": 1}, {"id": 2}, {"id": 3}, {"id": 4}, {"id": 5}
    ]
    assert len(srv.historico) == 3
    assert "cursor" not in srv.historico[0]["params"]


def test_protecao_contra_loop_de_cursor():
    cursores = iter([None, "c1", "c2"])

    def handler(metodo, rota, params, headers):
        c = params.get("cursor")
        assert c == next(cursores)
        nxt = "c1" if c is None else ("c2" if c == "c1" else "c1")
        return RespostaHttp(200, {"itens": [{"c": c}], "proximo_cursor": nxt})

    srv = ServidorSensores(handler)
    col = ColetorSensores(srv, "tok", sleep_fn=lambda _: None)
    with pytest.raises(ErroApi) as exc:
        col.coletar_leituras("EST-LOOP")
    assert exc.value.status_code is None
    assert len(srv.historico) == 3


def test_retry_503_com_backoff_exponencial():
    esperas = []
    chamadas = 0

    def handler(metodo, rota, params, headers):
        nonlocal chamadas
        chamadas += 1
        if chamadas < 3:
            return RespostaHttp(503)
        return RespostaHttp(200, {"itens": [{"ok": True}], "proximo_cursor": None})

    srv = ServidorSensores(handler)
    col = ColetorSensores(srv, "tok", max_tentativas=4, backoff_base=0.25, sleep_fn=esperas.append)
    res = col.coletar_leituras("E1")
    assert res == [{"ok": True}]
    assert esperas == [0.25, 0.5]


def test_retry_429_respeita_retry_after_case_insensitive():
    esperas = []
    chamadas = 0

    def handler(metodo, rota, params, headers):
        nonlocal chamadas
        chamadas += 1
        if chamadas == 1:
            return RespostaHttp(429, headers={"retry-after": "1.5"})
        if chamadas == 2:
            return RespostaHttp(429, headers={})  # fallback para backoff exponencial (tentativa 2 -> 0.2 * 2 = 0.4)
        return RespostaHttp(200, {"itens": [], "proximo_cursor": None})

    srv = ServidorSensores(handler)
    col = ColetorSensores(srv, "tok", max_tentativas=3, backoff_base=0.2, sleep_fn=esperas.append)
    assert col.coletar_leituras("E1") == []
    assert esperas == [1.5, 0.4]


def test_erro_conexao_esgota_tentativas_com_status_none():
    esperas = []

    def handler(metodo, rota, params, headers):
        raise ErroConexao("timeout")

    srv = ServidorSensores(handler)
    col = ColetorSensores(srv, "tok", max_tentativas=3, backoff_base=0.1, sleep_fn=esperas.append)
    with pytest.raises(ErroApi) as exc:
        col.coletar_leituras("E1")
    assert exc.value.status_code is None
    assert esperas == [0.1, 0.2]
    assert len(srv.historico) == 3


def test_esgotamento_502_propaga_status_code():
    esperas = []

    def handler(metodo, rota, params, headers):
        return RespostaHttp(502)

    srv = ServidorSensores(handler)
    col = ColetorSensores(srv, "tok", max_tentativas=2, backoff_base=0.5, sleep_fn=esperas.append)
    with pytest.raises(ErroApi) as exc:
        col.obter_resumo_estacao("E1")
    assert exc.value.status_code == 502
    assert esperas == [0.5]


def test_erro_definitivo_404_nao_retenta():
    esperas = []

    def handler(metodo, rota, params, headers):
        return RespostaHttp(404)

    srv = ServidorSensores(handler)
    col = ColetorSensores(srv, "tok", max_tentativas=5, sleep_fn=esperas.append)
    with pytest.raises(ErroApi) as exc:
        col.obter_resumo_estacao("INEXISTENTE")
    assert exc.value.status_code == 404
    assert esperas == []
    assert len(srv.historico) == 1


def test_401_renova_token_uma_vez_e_persiste_para_chamadas_futuras():
    renovacoes = 0
    esperas = []

    def renovar():
        nonlocal renovacoes
        renovacoes += 1
        return "tok-novo"

    def handler(metodo, rota, params, headers):
        if headers["Authorization"] != "Bearer tok-novo":
            return RespostaHttp(401)
        return RespostaHttp(200, {"temp": 23.0})

    srv = ServidorSensores(handler)
    col = ColetorSensores(srv, "tok-antigo", renovar_token=renovar, sleep_fn=esperas.append)
    assert col.obter_resumo_estacao("E1") == {"temp": 23.0}
    assert col.obter_resumo_estacao("E2") == {"temp": 23.0}
    assert renovacoes == 1
    assert esperas == []
    assert srv.historico[-1]["headers"]["Authorization"] == "Bearer tok-novo"


def test_401_persistente_nao_entra_em_loop_de_renovacao():
    renovacoes = 0

    def renovar():
        nonlocal renovacoes
        renovacoes += 1
        return f"tok-{renovacoes}"

    def handler(metodo, rota, params, headers):
        return RespostaHttp(401)

    srv = ServidorSensores(handler)
    col = ColetorSensores(srv, "tok-0", renovar_token=renovar, sleep_fn=lambda _: None)
    with pytest.raises(ErroApi) as exc:
        col.obter_resumo_estacao("E1")
    assert exc.value.status_code == 401
    assert renovacoes == 1
    assert len(srv.historico) == 2

    # Sem callback renovar_token -> falha na 1a tentativa
    srv2 = ServidorSensores(handler)
    col2 = ColetorSensores(srv2, "tok-0", sleep_fn=lambda _: None)
    with pytest.raises(ErroApi) as exc2:
        col2.obter_resumo_estacao("E1")
    assert exc2.value.status_code == 401
    assert len(srv2.historico) == 1


def test_cache_etag_304_e_isolamento_de_mutacao():
    versao = 1

    def handler(metodo, rota, params, headers):
        inm = headers.get("If-None-Match")
        if versao == 1:
            if inm == '"v1"':
                return RespostaHttp(304)
            return RespostaHttp(200, {"estacao": "E1", "alertas": ["vento"]}, headers={"etag": '"v1"'})
        return RespostaHttp(200, {"estacao": "E1", "alertas": []}, headers={"ETag": '"v2"'})

    srv = ServidorSensores(handler)
    col = ColetorSensores(srv, "tok", sleep_fn=lambda _: None)

    r1 = col.obter_resumo_estacao("E1")
    assert r1 == {"estacao": "E1", "alertas": ["vento"]}
    r1["alertas"].append("mutacao_externa")  # não pode corromper o cache!

    r2 = col.obter_resumo_estacao("E1")
    assert r2 == {"estacao": "E1", "alertas": ["vento"]}
    assert srv.historico[1]["headers"]["If-None-Match"] == '"v1"'

    versao = 2
    r3 = col.obter_resumo_estacao("E1")
    assert r3 == {"estacao": "E1", "alertas": []}


def test_etag_independente_por_estacao():
    def handler(metodo, rota, params, headers):
        est = rota.split("/")[2]
        etag = f'"{est}-1"'
        if headers.get("If-None-Match") == etag:
            return RespostaHttp(304)
        return RespostaHttp(200, {"id": est}, headers={"ETag": etag})

    srv = ServidorSensores(handler)
    col = ColetorSensores(srv, "tok", sleep_fn=lambda _: None)
    assert col.obter_resumo_estacao("A") == {"id": "A"}
    assert col.obter_resumo_estacao("B") == {"id": "B"}
    assert "If-None-Match" not in srv.historico[1]["headers"]
    assert col.obter_resumo_estacao("A") == {"id": "A"}
    assert srv.historico[2]["headers"]["If-None-Match"] == '"A-1"'


def test_validacoes_construtor_e_metodos():
    srv = ServidorSensores(lambda *a: RespostaHttp(200, {}))
    with pytest.raises(ValueError):
        ColetorSensores(srv, "")
    with pytest.raises(ValueError):
        ColetorSensores(srv, "tok", max_tentativas=0)
    with pytest.raises(ValueError):
        ColetorSensores(srv, "tok", max_tentativas=True)
    with pytest.raises(ValueError):
        ColetorSensores(srv, "tok", backoff_base=0)
    with pytest.raises(ValueError):
        ColetorSensores(srv, "tok", backoff_base=False)

    col = ColetorSensores(srv, "tok", sleep_fn=lambda _: None)
    with pytest.raises(ValueError):
        col.coletar_leituras("  ")
    with pytest.raises(ValueError):
        col.coletar_leituras("E1", limite_por_pagina=0)
    with pytest.raises(ValueError):
        col.obter_resumo_estacao("")
