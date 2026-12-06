import json
from pathlib import Path
import pytest
from clima_dados import processar_leituras


def _criar_arquivos(tmp_path: Path, linhas_csv: str, estacoes: list[dict], *, bom: bool = False, crlf: bool = False):
    conteudo = linhas_csv.replace("\n", "\r\n") if crlf else linhas_csv
    csv_path = tmp_path / "leituras.csv"
    csv_path.write_bytes(conteudo.encode("utf-8-sig" if bom else "utf-8"))
    json_path = tmp_path / "estacoes.json"
    json_path.write_text(json.dumps(estacoes, ensure_ascii=False), encoding="utf-8")
    return str(csv_path), str(json_path)


def test_agregacao_basica_estacoes_e_regioes(tmp_path):
    csv_txt = (
        "estacao_id,timestamp,temp_c,chuva_mm,umidade_pct\n"
        "E1,2026-03-01T10:00:00Z,20.0,0.0,60.0\n"
        "E1,2026-03-01T11:00:00Z,24.0,5.5,55.0\n"
        "E2,2026-03-01T10:00:00Z,18.0,10.0,80.0\n"
    )
    estacoes = [
        {"id": "E1", "nome": "Estação Central", "regiao": "Sudeste"},
        {"id": "E2", "nome": "Serra do Mar", "regiao": "Sudeste"},
    ]
    res = processar_leituras(*_criar_arquivos(tmp_path, csv_txt, estacoes))
    assert res["total_validas"] == 3
    assert res["descartados"] == 0
    assert res["duplicados_substituidos"] == 0
    assert res["estacoes"]["E1"]["temp_media"] == 22.0
    assert res["estacoes"]["E1"]["chuva_total_mm"] == 5.5
    assert res["por_regiao"]["Sudeste"] == {
        "estacoes_ativas": 2,
        "leituras_validas": 3,
        "temp_media": 20.67,
        "chuva_total_mm": 15.5,
    }


def test_bom_utf8_crlf_e_nomes_acentuados(tmp_path):
    csv_txt = (
        "estacao_id,timestamp,temp_c,chuva_mm,umidade_pct\n"
        "EST-SÃO,2026-03-01T08:00:00,25.5,0,70\n"
    )
    estacoes = [{"id": "EST-SÃO", "nome": "São José dos Pinhais", "regiao": "Região Sul"}]
    res = processar_leituras(*_criar_arquivos(tmp_path, csv_txt, estacoes, bom=True, crlf=True))
    assert res["total_validas"] == 1
    assert res["estacoes"]["EST-SÃO"]["nome"] == "São José dos Pinhais"
    assert res["por_regiao"]["Região Sul"]["estacoes_ativas"] == 1


def test_descarta_sentinelas_valores_invalidos_e_linhas_malformadas(tmp_path):
    csv_txt = (
        "estacao_id,timestamp,temp_c,chuva_mm,umidade_pct\n"
        "E1,2026-03-01T10:00:00Z,21.0,1.0,50.0\n"
        "E1,2026-03-01T11:00:00Z,-999,1.0,50.0\n"
        "E1,2026-03-01T12:00:00Z,22.0,-999.0,50.0\n"
        "E1,2026-03-01T13:00:00Z,22.0,0.0,105.0\n"
        "E1,2026-03-01T14:00:00Z,70.0,0.0,50.0\n"
        "E1,2026-03-01T15:00:00Z,22.0,-0.5,50.0\n"
        "E1,2026-03-01T16:00:00Z,NA,0.0,50.0\n"
        "E1,data-invalida,22.0,0.0,50.0\n"
        "E1,2026-03-01T17:00:00Z,22.0,0.0\n"
        ",2026-03-01T18:00:00Z,22.0,0.0,50.0\n"
    )
    estacoes = [{"id": "E1", "nome": "Alpha", "regiao": "Norte"}]
    res = processar_leituras(*_criar_arquivos(tmp_path, csv_txt, estacoes))
    assert res["total_validas"] == 1
    assert res["descartados"] == 9
    assert res["estacoes"]["E1"]["temp_media"] == 21.0


def test_deduplicacao_ultima_valida_vence_e_invalida_nao_sobrescreve(tmp_path):
    csv_txt = (
        "estacao_id,timestamp,temp_c,chuva_mm,umidade_pct\n"
        "E1,2026-03-01T10:00:00,20.0,1.0,60.0\n"
        "E1,2026-03-01T10:00:00Z,25.0,2.0,65.0\n"
        "E1,2026-03-01T10:00:00Z,-999,0.0,50.0\n"
    )
    estacoes = [{"id": "E1", "nome": "Alpha", "regiao": "Norte"}]
    res = processar_leituras(*_criar_arquivos(tmp_path, csv_txt, estacoes))
    assert res["total_validas"] == 1
    assert res["duplicados_substituidos"] == 1
    assert res["descartados"] == 1
    assert res["estacoes"]["E1"]["temp_media"] == 25.0
    assert res["estacoes"]["E1"]["chuva_total_mm"] == 2.0


def test_alerta_salto_termico_com_linhas_fora_de_ordem_no_csv(tmp_path):
    # Linhas embaralhadas: cronologicamente 10:00 (15°C) -> 11:30 (28°C, +13°C em 1.5h -> alerta!) -> 12:00 (27°C)
    csv_txt = (
        "estacao_id,timestamp,temp_c,chuva_mm,umidade_pct\n"
        "E1,2026-03-01T12:00:00Z,27.0,0.0,50.0\n"
        "E1,2026-03-01T10:00:00Z,15.0,0.0,50.0\n"
        "E1,2026-03-01T11:30:00Z,28.0,0.0,50.0\n"
    )
    estacoes = [{"id": "E1", "nome": "Serra", "regiao": "Sul"}]
    res = processar_leituras(*_criar_arquivos(tmp_path, csv_txt, estacoes))
    assert res["alertas"] == [
        {
            "estacao_id": "E1",
            "timestamp": "2026-03-01T11:30:00Z",
            "tipo": "salto_termico",
            "valor": 13.0,
        }
    ]


def test_salto_termico_fronteiras_exatas_tempo_e_diferenca(tmp_path):
    # Exatamente 12.0°C em 1h -> NÃO dispara (> 12.0)
    # 12.1°C em exatamente 2h (7200s) -> DISPARA (<= 7200)
    # 15.0°C em 2h00m01s (7201s) -> NÃO dispara
    csv_txt = (
        "estacao_id,timestamp,temp_c,chuva_mm,umidade_pct\n"
        "E1,2026-03-01T00:00:00Z,10.0,0.0,50.0\n"
        "E1,2026-03-01T01:00:00Z,22.0,0.0,50.0\n"
        "E1,2026-03-01T03:00:00Z,9.9,0.0,50.0\n"
        "E1,2026-03-01T05:00:01Z,24.9,0.0,50.0\n"
    )
    estacoes = [{"id": "E1", "nome": "Vale", "regiao": "Centro"}]
    res = processar_leituras(*_criar_arquivos(tmp_path, csv_txt, estacoes))
    assert res["alertas"] == [
        {
            "estacao_id": "E1",
            "timestamp": "2026-03-01T03:00:00Z",
            "tipo": "salto_termico",
            "valor": 12.1,
        }
    ]


def test_alerta_chuva_intensa_fronteira_e_ordenacao_alertas(tmp_path):
    csv_txt = (
        "estacao_id,timestamp,temp_c,chuva_mm,umidade_pct\n"
        "E2,2026-03-01T10:00:00Z,20.0,49.99,90.0\n"
        "E2,2026-03-01T11:00:00Z,33.0,50.0,95.0\n"
        "E1,2026-03-01T11:00:00Z,20.0,80.5,95.0\n"
    )
    estacoes = [{"id": "E1", "nome": "A", "regiao": "R1"}, {"id": "E2", "nome": "B", "regiao": "R1"}]
    res = processar_leituras(*_criar_arquivos(tmp_path, csv_txt, estacoes))
    assert res["alertas"] == [
        {"estacao_id": "E1", "timestamp": "2026-03-01T11:00:00Z", "tipo": "chuva_intensa", "valor": 80.5},
        {"estacao_id": "E2", "timestamp": "2026-03-01T11:00:00Z", "tipo": "chuva_intensa", "valor": 50.0},
        {"estacao_id": "E2", "timestamp": "2026-03-01T11:00:00Z", "tipo": "salto_termico", "valor": 13.0},
    ]


def test_estacao_sem_metadados_recebe_regiao_desconhecida(tmp_path):
    csv_txt = (
        "estacao_id,timestamp,temp_c,chuva_mm,umidade_pct\n"
        "EST-99,2026-03-01T10:00:00Z,19.0,0.0,50.0\n"
    )
    res = processar_leituras(*_criar_arquivos(tmp_path, csv_txt, []))
    assert res["estacoes"]["EST-99"]["nome"] == "EST-99"
    assert res["estacoes"]["EST-99"]["regiao"] == "desconhecida"
    assert "desconhecida" in res["por_regiao"]


def test_estacao_no_json_sem_leituras_nao_aparece_na_saida(tmp_path):
    csv_txt = (
        "estacao_id,timestamp,temp_c,chuva_mm,umidade_pct\n"
        "E1,2026-03-01T10:00:00Z,20.0,0.0,50.0\n"
    )
    estacoes = [
        {"id": "E1", "nome": "Ativa", "regiao": "Sul"},
        {"id": "E2", "nome": "Inativa", "regiao": "Norte"},
    ]
    res = processar_leituras(*_criar_arquivos(tmp_path, csv_txt, estacoes))
    assert set(res["estacoes"].keys()) == {"E1"}
    assert set(res["por_regiao"].keys()) == {"Sul"}


def test_csv_apenas_cabecalho_retorna_vazio(tmp_path):
    csv_txt = "estacao_id,timestamp,temp_c,chuva_mm,umidade_pct\n"
    res = processar_leituras(*_criar_arquivos(tmp_path, csv_txt, [{"id": "E1", "nome": "A", "regiao": "S"}]))
    assert res == {
        "total_validas": 0,
        "descartados": 0,
        "duplicados_substituidos": 0,
        "estacoes": {},
        "por_regiao": {},
        "alertas": [],
    }


def test_limites_fisicos_aceitos_exatamente(tmp_path):
    csv_txt = (
        "estacao_id,timestamp,temp_c,chuva_mm,umidade_pct\n"
        "E1,2026-03-01T00:00:00Z,-90.0,0.0,0.0\n"
        "E2,2026-03-01T00:00:00Z,65.0,0.0,100.0\n"
    )
    res = processar_leituras(*_criar_arquivos(tmp_path, csv_txt, []))
    assert res["total_validas"] == 2
    assert res["descartados"] == 0


def test_volume_grande_leituras(tmp_path):
    linhas = ["estacao_id,timestamp,temp_c,chuva_mm,umidade_pct"]
    for i in range(4000):
        dia = 1 + (i // 24) % 28
        hora = i % 24
        est = f"E{i % 5}"
        linhas.append(f"{est},2026-04-{dia:02d}T{hora:02d}:{(i % 60):02d}:00Z,{20 + (i % 10)},0.5,60")
    estacoes = [{"id": f"E{k}", "nome": f"Est {k}", "regiao": "R"} for k in range(5)]
    res = processar_leituras(*_criar_arquivos(tmp_path, "\n".join(linhas) + "\n", estacoes))
    assert res["descartados"] == 0
    assert res["total_validas"] + res["duplicados_substituidos"] == 4000
    assert res["por_regiao"]["R"]["estacoes_ativas"] == 5


def test_alertas_consideram_apenas_a_ultima_leitura_valida_da_chave(tmp_path):
    csv_txt = (
        "estacao_id,timestamp,temp_c,chuva_mm,umidade_pct\n"
        "E1,2026-03-01T01:00:00Z,20,0,70\n"
        "E1,2026-03-01T02:00:00Z,40,60,70\n"
        "E1,2026-03-01T02:00:00,22,0,70\n"
    )
    csv_path, json_path = _criar_arquivos(tmp_path, csv_txt, [])
    res = processar_leituras(csv_path, json_path)
    assert res["duplicados_substituidos"] == 1
    assert res["alertas"] == []
