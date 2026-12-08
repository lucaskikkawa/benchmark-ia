import json

from analise import agregar_metricas, detectar_alertas
from ingestao import carregar_estacoes, ingerir_leituras

_MODOS = frozenset({"half_up", "half_even"})
_CHAVES_REL = frozenset({
    "total_validas", "descartados", "ignorados_inativa",
    "duplicados_substituidos", "estacoes", "por_regiao", "alertas",
})


class ErroPipeline(Exception):
    """Erro estruturado indicando a etapa do pipeline onde a falha ocorreu."""

    def __init__(self, etapa: str, mensagem: str) -> None:
        super().__init__(f"[{etapa}] {mensagem}")
        self.etapa = etapa


def exportar_relatorio(relatorio: dict, caminho_saida_json: str) -> None:
    """Valida as 7 chaves do relatório final e grava JSON UTF-8 formatado."""
    if not isinstance(relatorio, dict) or set(relatorio.keys()) != _CHAVES_REL:
        raise ErroPipeline("exportacao", "Relatório deve conter exatamente as 7 chaves esperadas")
    if not isinstance(caminho_saida_json, str) or not caminho_saida_json.strip():
        raise ErroPipeline("exportacao", "Caminho de saída inválido")
    try:
        conteudo = json.dumps(relatorio, ensure_ascii=False, indent=2, sort_keys=True)
        with open(caminho_saida_json, "w", encoding="utf-8") as arq:
            arq.write(conteudo)
    except (OSError, TypeError, ValueError) as exc:
        raise ErroPipeline("exportacao", str(exc)) from exc


def processar_leituras(
    caminho_csv: str,
    caminho_estacoes_json: str,
    arredondamento: str = "half_up",
    caminho_saida_json: str | None = None,
) -> dict:
    """Orquestra ingestão, agregação, detecção de alertas e exportação opcional."""
    if not isinstance(arredondamento, str) or arredondamento not in _MODOS:
        raise ErroPipeline("parametros", "arredondamento deve ser 'half_up' ou 'half_even'")
    try:
        estacoes = carregar_estacoes(caminho_estacoes_json)
        ingerido = ingerir_leituras(caminho_csv, estacoes)
    except (ValueError, OSError) as exc:
        raise ErroPipeline("ingestao", str(exc)) from exc

    leituras, estat = ingerido["leituras"], ingerido["estatisticas"]
    try:
        metricas = agregar_metricas(leituras, estacoes, arredondamento=arredondamento)
    except (ValueError, OSError) as exc:
        raise ErroPipeline("agregacao", str(exc)) from exc
    try:
        alertas = detectar_alertas(leituras, arredondamento=arredondamento)
    except (ValueError, OSError) as exc:
        raise ErroPipeline("alertas", str(exc)) from exc

    relatorio = {**estat, **metricas, "alertas": alertas}
    if caminho_saida_json is not None:
        exportar_relatorio(relatorio, caminho_saida_json)
    return relatorio
