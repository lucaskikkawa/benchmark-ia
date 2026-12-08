from decimal import Decimal

import relatorio
from relatorio import DadosInsuficientesError
import sensores
import subindices
from subindices import classificar_iqa


def calcular_subindice(poluente: str, concentracao: float | int | Decimal | tuple) -> int:
    chave = sensores.normalizar_poluente(poluente)
    return subindices.calcular_subindice_normalizado(chave, sensores.normalizar_concentracao(chave, concentracao))


def avaliar_qualidade_ar(medicoes: dict, min_poluentes: int = 1) -> dict:
    min_p = relatorio.validar_min_poluentes(min_poluentes)
    return relatorio.montar_avaliacao(subindices.calcular_subindices(sensores.normalizar_medicoes(medicoes)), min_p)


def avaliar_lote(
    registros: list[dict],
    min_poluentes: int = 1,
    ordenar_por_gravidade: bool = False,
    data_inicio: str | None = None,
    data_fim: str | None = None,
) -> list[dict]:
    if not isinstance(registros, list) or not isinstance(ordenar_por_gravidade, bool):
        raise ValueError("Parâmetros inválidos")
    min_p = relatorio.validar_min_poluentes(min_poluentes)
    sensores.validar_janela_datas(data_inicio, data_fim)

    preparados = [
        (reg_norm, subindices.calcular_subindices(reg_norm["medicoes"]))
        for reg_norm in (sensores.normalizar_registro(reg) for reg in registros)
    ]

    avaliacoes: list[dict] = []
    for reg_norm, subs in preparados:
        item: dict = {"estacao": reg_norm["estacao"]}
        if "data" in reg_norm:
            item["data"] = reg_norm["data"]
        item.update(relatorio.montar_avaliacao(subs, min_poluentes=min_p))
        avaliacoes.append(item)
    return relatorio.filtrar_e_ordenar(avaliacoes, ordenar_por_gravidade, data_inicio, data_fim)


def resumir_lote(
    registros: list[dict],
    min_poluentes: int = 1,
    data_inicio: str | None = None,
    data_fim: str | None = None,
) -> dict:
    return relatorio.resumir_avaliacoes(avaliar_lote(registros, min_poluentes, False, data_inicio, data_fim))
