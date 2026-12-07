import copy
from datetime import datetime, timedelta
from decimal import Decimal
import json
from pathlib import Path
import random
import subprocess
import sys
import time
import unicodedata

import pytest

from analise import agregar_metricas, detectar_alertas
from clima_dados import ErroPipeline, exportar_relatorio, processar_leituras
from ingestao import carregar_estacoes, ingerir_leituras


def _criar_arquivos(tmp_path: Path, linhas_csv: str, estacoes, *, bom: bool = False, crlf: bool = False):
    conteudo = linhas_csv.replace("\n", "\r\n") if crlf else linhas_csv
    csv_path = tmp_path / "leituras.csv"
    csv_path.write_bytes(conteudo.encode("utf-8-sig" if bom else "utf-8"))
    json_path = tmp_path / "estacoes.json"
    json_path.write_text(json.dumps(estacoes, ensure_ascii=False), encoding="utf-8")
    return str(csv_path), str(json_path)


def _leitura(est_id: str, ts: str, temp: str, chuva: str, umid: str) -> dict:
    return {
        "estacao_id": est_id,
        "timestamp": ts,
        "temp_c": Decimal(temp),
        "chuva_mm": Decimal(chuva),
        "umidade_pct": Decimal(umid),
    }


# =============================================================================
# SEÇÃO 1 — TESTES DE INTEGRAÇÃO (11 testes = 50%): pipeline completo via clima_dados
# =============================================================================


def test_integracao_fluxo_completo_bom_crlf_colunas_reordenadas_e_idempotencia(tmp_path):
    csv_txt = (
        " umidade_pct , chuva_mm , estacao_id , temp_c , timestamp \n"
        "60.0,0.0,e1,20.0,2026-03-01T10:00:00Z\n"
        "55.0,5.5,E1,24.0,2026-03-01T11:00:00\n"
        "80.0,10.0,est-são,18.0,2026-03-01T10:00:00Z\n"
    )
    estacoes = [
        {"id": "E1", "nome": "Estação Central", "regiao": "Sudeste"},
        {"id": "EST-SÃO", "nome": "São José", "regiao": "Sudeste"},
    ]
    arqs = _criar_arquivos(tmp_path, csv_txt, estacoes, bom=True, crlf=True)
    res1 = processar_leituras(*arqs)
    res2 = processar_leituras(*arqs)
    assert res1 == res2
    assert set(res1.keys()) == {
        "total_validas", "descartados", "ignorados_inativa",
        "duplicados_substituidos", "estacoes", "por_regiao", "alertas",
    }
    assert res1["total_validas"] == 3
    assert res1["descartados"] == 0
    assert res1["ignorados_inativa"] == 0
    assert res1["duplicados_substituidos"] == 0
    assert res1["estacoes"]["E1"]["temp_media"] == 22.0
    assert res1["estacoes"]["E1"]["dias_com_chuva"] == 1
    assert res1["estacoes"]["EST-SÃO"]["nome"] == "São José"
    assert res1["por_regiao"]["Sudeste"] == {
        "estacoes_ativas": 2,
        "leituras_validas": 3,
        "temp_media": 20.67,
        "chuva_total_mm": 15.5,
    }


def test_integracao_csv_rfc4180_observacao_precedencia_e_deduplicacao(tmp_path):
    obs_nfd = unicodedata.normalize("NFD", "Manutenção")
    csv_txt = (
        "estacao_id,timestamp,temp_c,chuva_mm,umidade_pct,observacao\n"
        "\"EST\n 01\",2026-03-01T10:00:00Z,20.0,5.0,60.0,\"Chuva,\n\"\"normal\"\"\"\n"
        f"EST 01,2026-03-01T10:00:00Z,40.0,90.0,60.0,\"  {obs_nfd}\n \"\n"
        "E_OFF,2026-03-01T10:00:00Z,20.0,0.0,60.0,\"[TESTE] sensor\"\n"
        "E_OFF,2026-03-01T11:00:00Z,20.0,0.0,60.0,\"ok\"\n"
        "EST 01,2026-03-01T07:00:00-03:00,24.0,7.0,65.0,\"após manutencao concluída\"\n"
        "EST 01,2026-03-01T12:00:00Z,22.0,0.0,60.0,\" manutencao \"\n"
    )
    estacoes = [
        {"id": "EST 01", "nome": "Base", "regiao": "Sul", "ativa": True},
        {"id": "E_OFF", "nome": "Off", "regiao": "Sul", "ativa": False},
    ]
    res = processar_leituras(*_criar_arquivos(tmp_path, csv_txt, estacoes, bom=True, crlf=True))
    assert res["total_validas"] == 1
    assert res["descartados"] == 3
    assert res["ignorados_inativa"] == 1
    assert res["duplicados_substituidos"] == 1
    assert res["estacoes"]["EST 01"]["temp_media"] == 24.0
    assert res["estacoes"]["EST 01"]["chuva_total_mm"] == 7.0
    assert res["alertas"] == []


def test_integracao_normalizacao_nfc_fusos_bissexto_e_overflow_utc(tmp_path):
    id_nfd = unicodedata.normalize("NFD", "est   são")
    id_nfc = unicodedata.normalize("NFC", "EST SÃO")
    csv_txt = (
        "estacao_id,timestamp,temp_c,chuva_mm,umidade_pct\n"
        f" {id_nfd} ,2028-02-29T23:30:00-02:00,10.0,5.0,80.0\n"
        f"{id_nfc},2028-03-01T02:30:00Z,25.0,1.0,80.0\n"
        f"{id_nfc},2026-02-29T10:00:00Z,20.0,1.0,50.0\n"
        f"{id_nfc},2026-01-01T01:00:00+03:00,20.0,2.0,50.0\n"
        f"{id_nfc},0001-01-01T00:00:00+14:00,20.0,55.0,50.0\n"
        f"{id_nfc},9999-12-31T23:59:59-14:00,20.0,55.0,50.0\n"
        f"{id_nfc},0001-01-02T11:00:00+01:00,20.0,55.0,50.0\n"
    )
    estacoes = [{"id": f" {id_nfc.lower()} ", "nome": unicodedata.normalize("NFD", " São  Pedro "), "regiao": " Sul "}]
    res = processar_leituras(*_criar_arquivos(tmp_path, csv_txt, estacoes))
    assert res["total_validas"] == 4
    assert res["descartados"] == 3
    assert res["estacoes"][id_nfc]["nome"] == unicodedata.normalize("NFC", "São Pedro")
    assert res["estacoes"][id_nfc]["dias_com_chuva"] == 3
    assert res["alertas"] == [
        {"estacao_id": id_nfc, "timestamp": "0001-01-02T10:00:00Z", "tipo": "chuva_intensa", "valor": 55.0},
        {"estacao_id": id_nfc, "timestamp": "2028-03-01T02:30:00Z", "tipo": "salto_termico", "valor": 15.0},
    ]


def test_integracao_quatro_alertas_simultaneos_supressao_dedup_e_ordenacao(tmp_path):
    csv_txt = (
        "estacao_id,timestamp,temp_c,chuva_mm,umidade_pct\n"
        "E1,2026-03-01T10:00:00Z,35.0,0.0,40.0\n"
        "E1,2026-03-01T11:00:00Z,35.0,0.0,40.0\n"
        "E1,2026-03-01T11:00:00,20.0,0.0,40.0\n"
        "E1,2026-03-01T12:00:00Z,35.0,0.0,40.0\n"
        "E2,2026-03-01T10:00:00Z,35.0,30.0,40.0\n"
        "E2,2026-03-01T11:00:00Z,35.0,30.0,40.0\n"
        "E2,2026-03-01T12:00:00Z,48.0,50.0,40.0\n"
    )
    res = processar_leituras(*_criar_arquivos(tmp_path, csv_txt, []))
    assert res["duplicados_substituidos"] == 1
    assert res["alertas"] == [
        {"estacao_id": "E1", "timestamp": "2026-03-01T11:00:00Z", "tipo": "salto_termico", "valor": 15.0},
        {"estacao_id": "E1", "timestamp": "2026-03-01T12:00:00Z", "tipo": "salto_termico", "valor": 15.0},
        {"estacao_id": "E2", "timestamp": "2026-03-01T12:00:00Z", "tipo": "chuva_acumulada_24h", "valor": 110.0},
        {"estacao_id": "E2", "timestamp": "2026-03-01T12:00:00Z", "tipo": "chuva_intensa", "valor": 50.0},
        {"estacao_id": "E2", "timestamp": "2026-03-01T12:00:00Z", "tipo": "onda_calor", "valor": 39.33},
        {"estacao_id": "E2", "timestamp": "2026-03-01T12:00:00Z", "tipo": "salto_termico", "valor": 13.0},
    ]


def test_integracao_arredondamento_half_up_vs_half_even_ponta_a_ponta(tmp_path):
    csv_txt = (
        "estacao_id,timestamp,temp_c,chuva_mm,umidade_pct\n"
        "E1,2026-03-01T10:00:00Z,10.00,50.005,50.00\n"
        "E1,2026-03-01T11:00:00Z,10.01,50.000,50.01\n"
    )
    arqs = _criar_arquivos(tmp_path, csv_txt, [])
    res_up = processar_leituras(*arqs, arredondamento="half_up")
    res_ev = processar_leituras(*arqs, arredondamento="half_even")

    assert res_up["estacoes"]["E1"]["temp_media"] == 10.01
    assert res_up["estacoes"]["E1"]["chuva_total_mm"] == 100.01
    assert {(a["timestamp"], a["tipo"]): a["valor"] for a in res_up["alertas"]} == {
        ("2026-03-01T10:00:00Z", "chuva_intensa"): 50.01,
        ("2026-03-01T11:00:00Z", "chuva_acumulada_24h"): 100.01,
        ("2026-03-01T11:00:00Z", "chuva_intensa"): 50.0,
    }

    assert res_ev["estacoes"]["E1"]["temp_media"] == 10.0
    assert res_ev["estacoes"]["E1"]["chuva_total_mm"] == 100.0
    assert {(a["timestamp"], a["tipo"]): a["valor"] for a in res_ev["alertas"]} == {
        ("2026-03-01T10:00:00Z", "chuva_intensa"): 50.0,
        ("2026-03-01T11:00:00Z", "chuva_acumulada_24h"): 100.0,
        ("2026-03-01T11:00:00Z", "chuva_intensa"): 50.0,
    }


def test_integracao_exportacao_json_fallback_e_estacao_sem_leituras(tmp_path):
    csv_txt = (
        "estacao_id,timestamp,temp_c,chuva_mm,umidade_pct\n"
        "est-99,2026-03-01T10:00:00Z,19.0,0.0,50.0\n"
        "est-01,2026-03-01T10:00:00Z,21.0,0.0,50.0\n"
    )
    estacoes = [
        {"id": "EST-01", "nome": "Antiga", "regiao": "Norte", "ativa": False},
        {"id": " est-01 ", "nome": "Atualizada", "regiao": "Sul", "ativa": True},
        {"id": "SEM-DADOS", "nome": "Vazia", "regiao": "Oeste", "ativa": True},
    ]
    saida_path = tmp_path / "relatorio.json"
    res = processar_leituras(*_criar_arquivos(tmp_path, csv_txt, estacoes), caminho_saida_json=str(saida_path))
    assert set(res["estacoes"].keys()) == {"EST-01", "EST-99"}
    assert res["estacoes"]["EST-99"]["nome"] == "EST-99"
    assert res["estacoes"]["EST-99"]["regiao"] == "desconhecida"
    assert res["estacoes"]["EST-01"]["nome"] == "Atualizada"
    assert set(res["por_regiao"].keys()) == {"Sul", "desconhecida"}

    texto_json = saida_path.read_text(encoding="utf-8")
    assert json.loads(texto_json) == res
    assert texto_json == json.dumps(res, ensure_ascii=False, indent=2, sort_keys=True)


def test_integracao_csv_vazio_e_apenas_cabecalho_nao_altera_entradas(tmp_path):
    esperado = {
        "total_validas": 0, "descartados": 0, "ignorados_inativa": 0,
        "duplicados_substituidos": 0, "estacoes": {}, "por_regiao": {}, "alertas": [],
    }
    csv_hdr, json_p = _criar_arquivos(tmp_path, "estacao_id,timestamp,temp_c,chuva_mm,umidade_pct\n", [])
    antes_csv = Path(csv_hdr).read_bytes()
    antes_json = Path(json_p).read_bytes()
    assert processar_leituras(csv_hdr, json_p) == esperado
    assert Path(csv_hdr).read_bytes() == antes_csv
    assert Path(json_p).read_bytes() == antes_json

    arqs_vazio = _criar_arquivos(tmp_path, "", [])
    assert processar_leituras(*arqs_vazio) == esperado


def test_integracao_propagacao_erro_parametros_e_ingestao(tmp_path):
    csv_ok, json_ok = _criar_arquivos(
        tmp_path, "estacao_id,timestamp,temp_c,chuva_mm,umidade_pct\nE1,2026-03-01T10:00:00Z,20,0,50\n", []
    )
    with pytest.raises(ErroPipeline) as exc_param:
        processar_leituras(csv_ok, json_ok, arredondamento="floor")
    assert exc_param.value.etapa == "parametros"

    csv_bad, json_ok2 = _criar_arquivos(tmp_path, "estacao_id,timestamp,temp_c\n", [])
    with pytest.raises(ErroPipeline) as exc_hdr:
        processar_leituras(csv_bad, json_ok2)
    assert exc_hdr.value.etapa == "ingestao"
    assert isinstance(exc_hdr.value.__cause__, ValueError)

    csv_ok3, json_bad = _criar_arquivos(tmp_path, "estacao_id,timestamp,temp_c,chuva_mm,umidade_pct\n", {"id": "E1"})
    with pytest.raises(ErroPipeline) as exc_json:
        processar_leituras(csv_ok3, json_bad)
    assert exc_json.value.etapa == "ingestao"
    assert isinstance(exc_json.value.__cause__, ValueError)

    _, json_valido = _criar_arquivos(tmp_path, "estacao_id,timestamp,temp_c,chuva_mm,umidade_pct\n", [])
    with pytest.raises(ErroPipeline) as exc_missing:
        processar_leituras(str(tmp_path / "inexistente.csv"), json_valido)
    assert exc_missing.value.etapa == "ingestao"
    assert isinstance(exc_missing.value.__cause__, OSError)


def test_integracao_exportar_relatorio_e_erro_exportacao(tmp_path):
    valido = {
        "total_validas": 1, "descartados": 0, "ignorados_inativa": 0,
        "duplicados_substituidos": 0, "estacoes": {"E1": {"nome": "São"}},
        "por_regiao": {}, "alertas": [],
    }
    destino = tmp_path / "out.json"
    exportar_relatorio(valido, str(destino))
    assert json.loads(destino.read_text(encoding="utf-8")) == valido

    for ruim in (
        {"total_validas": 0},
        {**valido, "extra": 1},
        "nao_dict",
    ):
        with pytest.raises(ErroPipeline) as exc_e:
            exportar_relatorio(ruim, str(destino))
        assert exc_e.value.etapa == "exportacao"

    with pytest.raises(ErroPipeline) as exc_path:
        exportar_relatorio(valido, str(tmp_path / "pasta_inexistente" / "out.json"))
    assert exc_path.value.etapa == "exportacao"
    assert isinstance(exc_path.value.__cause__, OSError)

    csv_ok, json_ok = _criar_arquivos(tmp_path, "estacao_id,timestamp,temp_c,chuva_mm,umidade_pct\n", [])
    with pytest.raises(ErroPipeline) as exc_pipe_exp:
        processar_leituras(csv_ok, json_ok, caminho_saida_json=str(tmp_path / "nao_existe" / "rel.json"))
    assert exc_pipe_exp.value.etapa == "exportacao"


def test_integracao_invariantes_volume_grande_seed_fixa(tmp_path):
    rng = random.Random(99)
    estacoes = [
        {"id": f"E{k}", "nome": f"Est {k}", "regiao": "R1" if k < 3 else "R2", "ativa": (k != 4)}
        for k in range(5)
    ]
    linhas = ["timestamp,temp_c,estacao_id,umidade_pct,chuva_mm,observacao"]
    n_linhas = 3000
    for _ in range(n_linhas):
        r = rng.random()
        est = rng.choice(["E0", "e1", " E2 ", "E3", "E4", "E_EXTRA"])
        ts = f"2026-04-{rng.randint(1, 10):02d}T{rng.randint(0, 23):02d}:{rng.choice([0, 30]):02d}:00{rng.choice(['Z', '', '-03:00', '+02:00'])}"
        if r < 0.05:
            linhas.append(f"{ts},-999,{est},50,0,ok")
        elif r < 0.08:
            linhas.append(f"{ts},25,{est},50")
        elif r < 0.11:
            linhas.append(f"{ts},25,{est},50,0,manutencao")
        else:
            linhas.append(f"{ts},{rng.choice([15.0, 22.5, 35.0, 36.5, 38.0])},{est},{rng.choice([30.0, 60.0, 90.0])},{rng.choice([0.0, 0.0, 2.5, 55.0])},normal")

    res = processar_leituras(*_criar_arquivos(tmp_path, "\n".join(linhas) + "\n", estacoes))
    assert res["total_validas"] + res["descartados"] + res["ignorados_inativa"] + res["duplicados_substituidos"] == n_linhas
    assert "E4" not in res["estacoes"]
    assert all(a["estacao_id"] != "E4" for a in res["alertas"])
    assert sum(e["leituras_validas"] for e in res["estacoes"].values()) == res["total_validas"]
    assert sum(r["leituras_validas"] for r in res["por_regiao"].values()) == res["total_validas"]
    assert sum(r["estacoes_ativas"] for r in res["por_regiao"].values()) == len(res["estacoes"])
    chaves_alertas = [(a["timestamp"], a["estacao_id"], a["tipo"]) for a in res["alertas"]]
    assert chaves_alertas == sorted(chaves_alertas)
    assert any(a["tipo"] == "chuva_acumulada_24h" for a in res["alertas"])
    for reg, dados_reg in res["por_regiao"].items():
        soma_est = sum(Decimal(str(e["chuva_total_mm"])) for e in res["estacoes"].values() if e["regiao"] == reg)
        assert Decimal(str(dados_reg["chuva_total_mm"])) == soma_est


def test_integracao_desempenho_janela_24h_25000_leituras_subprocesso(tmp_path):
    base = datetime(2026, 5, 1, 0, 0, 0)
    linhas = ["estacao_id,timestamp,temp_c,chuva_mm,umidade_pct"]
    for i in range(25000):
        ts = (base + timedelta(seconds=i * 3)).strftime("%Y-%m-%dT%H:%M:%SZ")
        linhas.append(f"E1,{ts},22.0,0.01,70.0")
    csv_path, json_path = _criar_arquivos(tmp_path, "\n".join(linhas) + "\n", [])
    raiz = str(Path(__file__).resolve().parent.parent)

    script = f"""
import time
from clima_dados import processar_leituras
t0 = time.perf_counter()
res = processar_leituras({csv_path!r}, {json_path!r})
dt = time.perf_counter() - t0
assert res["total_validas"] == 25000
assert res["estacoes"]["E1"]["chuva_total_mm"] == 250.0
assert len(res["alertas"]) == 15001
assert res["alertas"][0]["tipo"] == "chuva_acumulada_24h"
assert res["alertas"][0]["valor"] == 100.0
assert res["alertas"][-1]["valor"] == 250.0
print(f"OK {{dt:.4f}}")
"""
    proc = subprocess.run([sys.executable, "-c", script], cwd=raiz, capture_output=True, text=True, timeout=20.0)
    assert proc.returncode == 0, f"Falhou: {proc.stderr}"
    assert proc.stdout.strip().startswith("OK "), proc.stdout


# =============================================================================
# SEÇÃO 2 — TESTES POR ETAPA COM ENTRADAS FIXAS (11 testes = 50%)
# Cada módulo é testado isoladamente sem depender da saída de outro módulo do solver.
# =============================================================================

# --- Etapa 1: ingestao.py (4 testes) ---


def test_etapa_ingestao_carregar_estacoes_normalizacao_e_validacao(tmp_path):
    id_nfd = unicodedata.normalize("NFD", "  est   são ")
    id_nfc = unicodedata.normalize("NFC", "EST SÃO")
    json_path = tmp_path / "est.json"
    json_path.write_text(
        json.dumps(
            [
                {"id": id_nfd, "nome": "Antiga", "regiao": "Norte", "ativa": False},
                {"id": id_nfc.lower(), "nome": unicodedata.normalize("NFD", "  São   José "), "regiao": "  Sul\t "},
                {"id": "e2", "nome": "   ", "regiao": None},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    mapa = carregar_estacoes(str(json_path))
    assert mapa == {
        id_nfc: {"nome": unicodedata.normalize("NFC", "São José"), "regiao": "Sul", "ativa": True},
        "E2": {"nome": "E2", "regiao": "desconhecida", "ativa": True},
    }

    for ruim in ({"id": "E1"}, [{"nome": "A"}], [{"id": "  "}], [{"id": 1}], [{"id": "E1", "ativa": 0}], [{"id": "E1", "ativa": "false"}], [{"id": "E1", "nome": 5}], [{"id": "E1", "regiao": []}]):
        json_path.write_text(json.dumps(ruim), encoding="utf-8")
        with pytest.raises(ValueError):
            carregar_estacoes(str(json_path))


def test_etapa_ingestao_limpeza_limites_e_contrato_intermediario(tmp_path):
    csv_txt = (
        "estacao_id,timestamp,temp_c,chuva_mm,umidade_pct\n"
        "e2,2026-03-01T23:59:59-14:00,65.0,0.0,100.0\n"
        "e1,2026-03-01T00:00:00+14:00,-90.0,0.0,0.0\n"
        "E1,2026-03-01T11:00:00Z,-999,1.0,50.0\n"
        "E1,2026-03-01T12:00:00Z,22.0,-999.0,50.0\n"
        "E1,2026-03-01T13:00:00Z,22.0,0.0,105.0\n"
        "E1,2026-03-01T14:00:00Z,70.0,0.0,50.0\n"
        "E1,2026-03-01T15:00:00Z,22.0,-0.5,50.0\n"
        "E1,2026-03-01T16:00:00Z,NaN,0.0,50.0\n"
        "E1,2026-03-01T16:10:00Z,inf,0.0,50.0\n"
        "E1,2026-03-01T16:20:00Z,\"22,5\",0.0,50.0\n"
        "E1,2026-03-01T16:30:00Z,1_0.0,0.0,50.0\n"
        "E1,٢٠٢٦-03-01T17:00:00Z,22.0,0.0,50.0\n"
        "E1,2026-03-01T17:00:00+14:01,22.0,0.0,50.0\n"
        "E1,2026-03-01T17:00:00Z,22.0,0.0\n"
        ",2026-03-01T18:00:00Z,22.0,0.0,50.0\n"
    )
    csv_p = tmp_path / "dados.csv"
    csv_p.write_text(csv_txt, encoding="utf-8")
    out = ingerir_leituras(str(csv_p), {})
    assert out["estatisticas"] == {"total_validas": 2, "descartados": 13, "ignorados_inativa": 0, "duplicados_substituidos": 0}
    assert out["leituras"] == [
        _leitura("E1", "2026-02-28T10:00:00Z", "-90.0", "0.0", "0.0"),
        _leitura("E2", "2026-03-02T13:59:59Z", "65.0", "0.0", "100.0"),
    ]
    assert all(isinstance(r["temp_c"], Decimal) and isinstance(r["chuva_mm"], Decimal) and isinstance(r["umidade_pct"], Decimal) for r in out["leituras"])

    for bad_hdr in ("estacao_id,timestamp,temp_c,chuva_mm\n", "estacao_id,timestamp,temp_c,chuva_mm,umidade_pct,extra\n", "estacao_id,timestamp,temp_c,temp_c,umidade_pct\n"):
        csv_p.write_text(bad_hdr, encoding="utf-8")
        with pytest.raises(ValueError):
            ingerir_leituras(str(csv_p), {})

    csv_p.write_text("estacao_id,timestamp,temp_c,chuva_mm,umidade_pct\n", encoding="utf-8")
    for bad_est in (["E1"], {"e1": {"ativa": True}}, {"E1": {"ativa": "nao"}}):
        with pytest.raises(ValueError):
            ingerir_leituras(str(csv_p), bad_est)


def test_etapa_ingestao_precedencia_inativa_dedup_e_imutabilidade(tmp_path):
    csv_txt = (
        "estacao_id,timestamp,temp_c,chuva_mm,umidade_pct,observacao\n"
        "E_OFF,2026-03-01T10:00:00Z,20.0,0.0,50.0,\"[teste] x\"\n"
        "E_OFF,2026-03-01T10:00:00Z,20.0,0.0,50.0,ok\n"
        "E_OFF,2026-03-01T10:00:00Z,21.0,0.0,50.0,ok\n"
        "e1,2026-03-01T10:00:00,20.0,55.0,60.0,ok\n"
        "E1,2026-03-01T07:00:00-03:00,25.0,2.0,65.0,ok\n"
        "E1,2026-03-01T12:00:00+02:00,-999,0.0,50.0,ok\n"
    )
    csv_p = tmp_path / "prec.csv"
    csv_p.write_text(csv_txt, encoding="utf-8")
    est_fixo = {
        "E_OFF": {"nome": "Off", "regiao": "Sul", "ativa": False},
        "E1": {"nome": "On", "regiao": "Sul", "ativa": True},
    }
    copia = copy.deepcopy(est_fixo)
    out = ingerir_leituras(str(csv_p), est_fixo)
    assert est_fixo == copia
    assert out["estatisticas"] == {"total_validas": 1, "descartados": 2, "ignorados_inativa": 2, "duplicados_substituidos": 1}
    assert out["leituras"] == [_leitura("E1", "2026-03-01T10:00:00Z", "25.0", "2.0", "65.0")]


def test_etapa_ingestao_csv_vazio_e_rfc4180_multiline(tmp_path):
    vazio = tmp_path / "vazio.csv"
    vazio.write_bytes(b"")
    assert ingerir_leituras(str(vazio), {}) == {
        "leituras": [],
        "estatisticas": {"total_validas": 0, "descartados": 0, "ignorados_inativa": 0, "duplicados_substituidos": 0},
    }

    rfc = tmp_path / "rfc.csv"
    conteudo = (
        "observacao,estacao_id,timestamp,temp_c,chuva_mm,umidade_pct\r\n"
        "\"linha1,\r\n\"\"citacao\"\"\",\"EST\r\n 01\",2026-03-01T10:00:00Z,21.5,4.0,65.0\r\n"
    )
    rfc.write_bytes(conteudo.encode("utf-8-sig"))
    out = ingerir_leituras(str(rfc), {})
    assert out["leituras"] == [_leitura("EST 01", "2026-03-01T10:00:00Z", "21.5", "4.0", "65.0")]


# --- Etapa 2: analise.detectar_alertas (4 testes) ---


def test_etapa_alertas_salto_termico_fronteiras_fora_de_ordem_e_imutabilidade():
    # Entrada deliberadamente fora de ordem cronológica
    entrada = [
        _leitura("E1", "2026-03-01T05:00:01Z", "25.09", "0.0", "50.0"),  # delta 7201s -> NÃO dispara
        _leitura("E1", "2026-03-01T01:00:00Z", "22.10", "0.0", "50.0"),  # diff 12.00 exato -> NÃO dispara
        _leitura("E1", "2026-03-01T03:00:00Z", "10.09", "0.0", "50.0"),  # delta 7200s, diff 12.01 -> DISPARA
        _leitura("E1", "2026-03-01T00:00:00Z", "10.10", "0.0", "50.0"),
    ]
    copia = copy.deepcopy(entrada)
    res = detectar_alertas(entrada)
    assert entrada == copia
    assert res == [
        {"estacao_id": "E1", "timestamp": "2026-03-01T03:00:00Z", "tipo": "salto_termico", "valor": 12.01}
    ]


def test_etapa_alertas_onda_calor_e_chuva_intensa():
    entrada = [
        _leitura("E1", "2026-03-01T10:00:00Z", "35.0", "49.99", "30.0"),
        _leitura("E1", "2026-03-01T12:00:00Z", "36.0", "50.00", "30.0"),  # chuva_intensa fronteira exata
        _leitura("E1", "2026-03-01T14:00:00Z", "37.0", "0.0", "30.0"),    # onda_calor #1 (média 36.0)
        _leitura("E1", "2026-03-01T15:00:00Z", "38.0", "0.0", "30.0"),    # onda_calor #2 (média 37.0)
        _leitura("E1", "2026-03-01T17:00:01Z", "40.0", "0.0", "30.0"),    # gap 7201s -> interrompe
        _leitura("E1", "2026-03-01T18:00:00Z", "34.99", "0.0", "30.0"),   # < 35.0 -> interrompe
    ]
    res = detectar_alertas(entrada)
    assert res == [
        {"estacao_id": "E1", "timestamp": "2026-03-01T12:00:00Z", "tipo": "chuva_intensa", "valor": 50.0},
        {"estacao_id": "E1", "timestamp": "2026-03-01T14:00:00Z", "tipo": "onda_calor", "valor": 36.0},
        {"estacao_id": "E1", "timestamp": "2026-03-01T15:00:00Z", "tipo": "onda_calor", "valor": 37.0},
    ]


def test_etapa_alertas_chuva_24h_fronteira_86400s_e_arredondamento():
    entrada = [
        _leitura("E1", "2026-03-01T00:00:00Z", "20.0", "33.33", "80.0"),
        _leitura("E1", "2026-03-01T12:00:00Z", "20.0", "33.33", "80.0"),
        _leitura("E1", "2026-03-02T00:00:00Z", "20.0", "33.345", "80.0"),  # +86400s exato: soma 100.005
        _leitura("E1", "2026-03-02T00:00:01Z", "20.0", "33.31", "80.0"),   # +86401s: primeira sai -> 99.985 (< 100)
    ]
    res_up = detectar_alertas(entrada, arredondamento="half_up")
    res_ev = detectar_alertas(entrada, arredondamento="half_even")
    assert res_up == [{"estacao_id": "E1", "timestamp": "2026-03-02T00:00:00Z", "tipo": "chuva_acumulada_24h", "valor": 100.01}]
    assert res_ev == [{"estacao_id": "E1", "timestamp": "2026-03-02T00:00:00Z", "tipo": "chuva_acumulada_24h", "valor": 100.0}]


def test_etapa_alertas_contrato_juncao_rejeita_entradas_invalidas():
    ok = _leitura("E1", "2026-03-01T10:00:00Z", "20.0", "0.0", "50.0")
    with pytest.raises(ValueError):
        detectar_alertas([ok], arredondamento="trunc")

    casos_invalidos = [
        "nao_lista",
        [{"estacao_id": "E1"}],                                                           # chaves faltando
        [_leitura("e1", "2026-03-01T10:00:00Z", "20.0", "0.0", "50.0")],                  # minúsculo
        [_leitura(unicodedata.normalize("NFD", "EST SÃO"), "2026-03-01T10:00:00Z", "20.0", "0.0", "50.0")],  # NFD
        [_leitura("E1  A", "2026-03-01T10:00:00Z", "20.0", "0.0", "50.0")],               # espaço duplo
        [_leitura("E1", "2026-03-01T10:00:00", "20.0", "0.0", "50.0")],                   # sem Z
        [_leitura("E1", "2026-03-01T10:00:00-03:00", "20.0", "0.0", "50.0")],             # offset não convertido
        [{**ok, "temp_c": 20.0}],                                                         # float em vez de Decimal
        [{**ok, "chuva_mm": Decimal("NaN")}],                                             # não finito
        [_leitura("E1", "2026-03-01T10:00:00Z", "70.0", "0.0", "50.0")],                  # fora limite físico
        [ok, copy.deepcopy(ok)],                                                          # duplicata
    ]
    for caso in casos_invalidos:
        with pytest.raises(ValueError):
            detectar_alertas(caso)


# --- Etapa 3: analise.agregar_metricas (3 testes) ---


def test_etapa_agregacao_estacoes_regioes_dias_chuva_fallback_e_imutabilidade():
    leituras = [
        _leitura("E1", "2026-03-01T10:00:00Z", "20.0", "1.0", "60.0"),
        _leitura("E1", "2026-03-01T22:00:00Z", "24.0", "2.5", "80.0"),
        _leitura("E1", "2026-03-02T03:00:00Z", "22.0", "0.0", "70.0"),
        _leitura("E2", "2026-03-01T10:00:00Z", "18.0", "10.0", "90.0"),
        _leitura("E99", "2026-03-01T10:00:00Z", "15.0", "0.5", "50.0"),
    ]
    estacoes = {
        "E1": {"nome": "Central", "regiao": "Sul", "ativa": True},
        "E2": {"nome": "Serra", "regiao": "Sul", "ativa": True},
        "SEM": {"nome": "SemLeitura", "regiao": "Norte", "ativa": True},
    }
    l_copia, e_copia = copy.deepcopy(leituras), copy.deepcopy(estacoes)
    res = agregar_metricas(leituras, estacoes)
    assert leituras == l_copia and estacoes == e_copia

    assert set(res["estacoes"].keys()) == {"E1", "E2", "E99"}
    assert res["estacoes"]["E1"] == {
        "nome": "Central", "regiao": "Sul", "leituras_validas": 3,
        "temp_min": 20.0, "temp_max": 24.0, "temp_media": 22.0,
        "chuva_total_mm": 3.5, "umidade_media": 70.0, "dias_com_chuva": 1,
    }
    assert res["estacoes"]["E99"]["nome"] == "E99"
    assert res["estacoes"]["E99"]["regiao"] == "desconhecida"
    # Média regional ponderada igualmente por leitura: (20+24+22+18)/4 = 21.0
    assert res["por_regiao"] == {
        "Sul": {"estacoes_ativas": 2, "leituras_validas": 4, "temp_media": 21.0, "chuva_total_mm": 13.5},
        "desconhecida": {"estacoes_ativas": 1, "leituras_validas": 1, "temp_media": 15.0, "chuva_total_mm": 0.5},
    }


def test_etapa_agregacao_half_up_vs_half_even_e_lista_vazia():
    assert agregar_metricas([], {}) == {"estacoes": {}, "por_regiao": {}}
    leituras = [
        _leitura("E1", "2026-03-01T10:00:00Z", "10.00", "1.005", "50.00"),
        _leitura("E1", "2026-03-01T11:00:00Z", "10.01", "0.000", "50.01"),
    ]
    res_up = agregar_metricas(leituras, {}, arredondamento="half_up")
    res_ev = agregar_metricas(leituras, {}, arredondamento="half_even")
    assert res_up["estacoes"]["E1"]["temp_media"] == 10.01
    assert res_up["estacoes"]["E1"]["umidade_media"] == 50.01
    assert res_up["estacoes"]["E1"]["chuva_total_mm"] == 1.01
    assert res_up["por_regiao"]["desconhecida"]["temp_media"] == 10.01

    assert res_ev["estacoes"]["E1"]["temp_media"] == 10.0
    assert res_ev["estacoes"]["E1"]["umidade_media"] == 50.0
    assert res_ev["estacoes"]["E1"]["chuva_total_mm"] == 1.0
    assert res_ev["por_regiao"]["desconhecida"]["temp_media"] == 10.0


def test_etapa_agregacao_contrato_juncao_rejeita_invalidos_duplicados_e_inativa():
    ok = _leitura("E1", "2026-03-01T10:00:00Z", "20.0", "0.0", "50.0")
    with pytest.raises(ValueError):
        agregar_metricas([ok], {}, arredondamento="ceil")
    with pytest.raises(ValueError):
        agregar_metricas([ok], {"E1": {"nome": "Off", "regiao": "Sul", "ativa": False}})
    with pytest.raises(ValueError):
        agregar_metricas([ok], {"e1": {"nome": "A", "regiao": "S", "ativa": True}})
    with pytest.raises(ValueError):
        agregar_metricas([ok], [])
    with pytest.raises(ValueError):
        agregar_metricas([ok, copy.deepcopy(ok)], {})
    with pytest.raises(ValueError):
        agregar_metricas([_leitura("E1", "2026-03-01T10:00:00", "20.0", "0.0", "50.0")], {})
    with pytest.raises(ValueError):
        agregar_metricas([{**ok, "umidade_pct": 50.0}], {})
