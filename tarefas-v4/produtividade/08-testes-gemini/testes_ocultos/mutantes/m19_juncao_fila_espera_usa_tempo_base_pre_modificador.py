from decimal import Decimal
import math

from classificador import NIVEIS, ORDEM_NIVEIS, PRIORIDADE, classificar_normalizado
from validacao import ErroValidacao, normalizar_id, normalizar_paciente

CHAVES_CLASSIFICACAO = (
    "nivel",
    "cor",
    "tempo_max_min",
    "ajuste_idade",
    "ajuste_gestante",
    "escore_choque",
    "choque_exato",
)


class ErroFila(ValueError):
    """Erro da camada de gestão e ordenação da fila de triagem."""


def _validar_tempo_espera(valor) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int) or valor < 0:
        raise ErroFila("tempo_espera_min deve ser inteiro >= 0")
    return valor


def _validar_classificacao(classificacao: dict) -> None:
    if not isinstance(classificacao, dict):
        raise ErroFila("classificacao deve ser um dicionário")
    for chave in CHAVES_CLASSIFICACAO:
        if chave not in classificacao:
            raise ErroFila(f"Chave obrigatória ausente na classificação: {chave}")
    if classificacao["nivel"] not in NIVEIS:
        raise ErroFila("nivel de classificação inválido")
    tempo = classificacao["tempo_max_min"]
    if isinstance(tempo, bool) or not isinstance(tempo, int) or tempo < 0:
        raise ErroFila("tempo_max_min inválido na classificação")
    for chave in ("ajuste_idade", "ajuste_gestante"):
        if not isinstance(classificacao[chave], bool):
            raise ErroFila(f"{chave} deve ser booleano na classificação")
    escore = classificacao["escore_choque"]
    if isinstance(escore, bool) or not isinstance(escore, (int, float)) or not math.isfinite(float(escore)):
        raise ErroFila("escore_choque inválido na classificação")
    choque = classificacao["choque_exato"]
    if not isinstance(choque, Decimal) or not choque.is_finite() or choque <= 0:
        raise ErroFila("choque_exato deve ser Decimal finito positivo na classificação")


def escalonar_por_espera(classificacao: dict, tempo_espera_min: int) -> dict:
    _validar_classificacao(classificacao)
    espera = _validar_tempo_espera(tempo_espera_min)

    nivel = classificacao["nivel"]
    cor = classificacao["cor"]
    tempo_max = classificacao["tempo_max_min"]
    escalado = False

    if espera > tempo_max and nivel != "emergencia":
        nivel = ORDEM_NIVEIS[PRIORIDADE[nivel] + 1]
        cor, tempo_max = NIVEIS[nivel]
        escalado = True

    return {
        "nivel": nivel,
        "cor": cor,
        "tempo_max_min": tempo_max,
        "ajuste_idade": classificacao["ajuste_idade"],
        "ajuste_gestante": classificacao["ajuste_gestante"],
        "escore_choque": classificacao["escore_choque"],
        "choque_exato": classificacao["choque_exato"],
        "escalado_por_espera": escalado,
    }


def ordenar_fila_triagem(pacientes: list[dict]) -> list[dict]:
    if not isinstance(pacientes, list):
        raise ErroFila("pacientes deve ser uma lista")

    vistos: set[str] = set()
    avaliados: list[tuple[tuple, dict]] = []

    for p in pacientes:
        if not isinstance(p, dict):
            raise ErroFila("cada paciente deve ser um dicionário")
        if "id" not in p:
            raise ErroFila("id obrigatório deve ser string não vazia")
        try:
            pid = normalizar_id(p["id"])
        except ErroValidacao as exc:
            raise ErroFila(str(exc)) from exc

        pid_chave = pid.casefold()
        if pid_chave in vistos:
            raise ErroFila(f"id duplicado na fila: {pid}")
        vistos.add(pid_chave)

        if "tempo_espera_min" not in p:
            raise ErroFila("tempo_espera_min é obrigatório")
        espera = _validar_tempo_espera(p["tempo_espera_min"])

        norm = normalizar_paciente(p)
        classif = classificar_normalizado(norm)
        desloc = int(classif["ajuste_idade"]) + int(classif["ajuste_gestante"])
        if desloc > 0:
            nivel_base = ORDEM_NIVEIS[PRIORIDADE[classif["nivel"]] - desloc]
            classif_base = dict(classif, tempo_max_min=NIVEIS[nivel_base][1])
            escalado = escalonar_por_espera(classif_base, espera)
            if not escalado["escalado_por_espera"]:
                escalado["tempo_max_min"] = classif["tempo_max_min"]
        else:
            escalado = escalonar_por_espera(classif, espera)

        chave = (
            -PRIORIDADE[escalado["nivel"]],
            -espera,
            -escalado["choque_exato"],
            pid_chave,
            pid,
        )
        saida = {
            "id": pid,
            "nivel": escalado["nivel"],
            "cor": escalado["cor"],
            "tempo_max_min": escalado["tempo_max_min"],
            "ajuste_idade": escalado["ajuste_idade"],
            "ajuste_gestante": escalado["ajuste_gestante"],
            "escalado_por_espera": escalado["escalado_por_espera"],
            "escore_choque": escalado["escore_choque"],
        }
        avaliados.append((chave, saida))

    avaliados.sort(key=lambda item: item[0])
    return [item[1] for item in avaliados]
