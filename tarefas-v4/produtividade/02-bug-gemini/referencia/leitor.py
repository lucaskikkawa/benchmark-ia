import csv
import math
from pathlib import Path
import unicodedata

COLUNAS_ESPERADAS = [
    "aluno", "presencas", "total_aulas", "faltas_abonadas", "nota_recuperacao",
    "codigo", "nota", "peso", "obrigatoria", "dias_atraso",
]
_VERDADEIROS = {"true", "1", "sim"}
_FALSOS = {"", "false", "0", "nao", "não"}


def normalizar_texto(texto: str) -> str:
    """Normaliza texto para Unicode NFC com colapso de espaços."""
    if not isinstance(texto, str):
        raise ValueError("Texto deve ser string")
    norm = " ".join(unicodedata.normalize("NFC", texto).split())
    if not norm:
        raise ValueError("Texto não pode ser vazio")
    return norm


def _parse_int(valor: str, nome: str, padrao: int | None = None) -> int:
    bruto = valor.strip()
    if not bruto:
        if padrao is not None:
            return padrao
        raise ValueError(f"{nome} obrigatório")
    try:
        return int(bruto, 10)
    except ValueError as exc:
        raise ValueError(f"{nome} inválido") from exc


def _parse_float(valor: str, nome: str, permitir_vazio: bool = False) -> float | None:
    bruto = valor.strip()
    if not bruto:
        if permitir_vazio:
            return None
        raise ValueError(f"{nome} obrigatório")
    try:
        num = float(bruto)
    except ValueError as exc:
        raise ValueError(f"{nome} inválido") from exc
    if not math.isfinite(num):
        raise ValueError(f"{nome} deve ser finito")
    return num


def _parse_bool(valor: str) -> bool:
    chave = valor.strip().casefold()
    if chave in _VERDADEIROS:
        return True
    if chave in _FALSOS:
        return False
    raise ValueError(f"Booleano inválido: {valor!r}")


def carregar_turma(caminho_csv: str | Path) -> list[dict]:
    """Lê um CSV de turma e agrupa avaliações por aluno validando consistência."""
    with Path(caminho_csv).open("r", encoding="utf-8-sig", newline="") as arq:
        leitor = csv.reader(arq)
        cabecalho = next(leitor, None)
        if cabecalho is None or [c.strip() for c in cabecalho] != COLUNAS_ESPERADAS:
            raise ValueError("Cabeçalho CSV ausente ou inválido")

        alunos: dict[str, dict] = {}
        codigos_por_aluno: dict[str, set[str]] = {}
        for linha in leitor:
            if not linha or all(not c.strip() for c in linha):
                continue
            if len(linha) != len(COLUNAS_ESPERADAS):
                raise ValueError("Linha CSV com número de colunas inválido")

            nome = normalizar_texto(linha[0])
            chave = nome.casefold()
            presencas = _parse_int(linha[1], "presencas")
            total_aulas = _parse_int(linha[2], "total_aulas")
            faltas_abonadas = _parse_int(linha[3], "faltas_abonadas", padrao=0)
            nota_rec = _parse_float(linha[4], "nota_recuperacao", permitir_vazio=True)
            codigo = normalizar_texto(linha[5])
            nota = _parse_float(linha[6], "nota")
            peso = _parse_float(linha[7], "peso")
            obrigatoria = _parse_bool(linha[8])
            dias_atraso = _parse_int(linha[9], "dias_atraso", padrao=0)

            if chave not in alunos:
                alunos[chave] = {
                    "aluno": nome, "presencas": presencas, "total_aulas": total_aulas,
                    "faltas_abonadas": faltas_abonadas, "nota_recuperacao": nota_rec, "avaliacoes": [],
                }
                codigos_por_aluno[chave] = set()
            else:
                reg = alunos[chave]
                metadados = (reg["presencas"], reg["total_aulas"], reg["faltas_abonadas"], reg["nota_recuperacao"])
                if metadados != (presencas, total_aulas, faltas_abonadas, nota_rec):
                    raise ValueError(f"Metadados divergentes para {nome!r}")

            chave_cod = codigo.casefold()
            if chave_cod in codigos_por_aluno[chave]:
                raise ValueError(f"Código duplicado {codigo!r} para {nome!r}")
            codigos_por_aluno[chave].add(chave_cod)
            alunos[chave]["avaliacoes"].append({
                "codigo": codigo, "nota": nota, "peso": peso,
                "obrigatoria": obrigatoria, "dias_atraso": dias_atraso,
            })

    return list(alunos.values())
