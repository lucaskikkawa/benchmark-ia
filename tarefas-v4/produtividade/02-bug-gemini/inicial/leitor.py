import csv
from pathlib import Path

COLUNAS_ESPERADAS = [
    "aluno",
    "presencas",
    "total_aulas",
    "faltas_abonadas",
    "nota_recuperacao",
    "codigo",
    "nota",
    "peso",
    "obrigatoria",
    "dias_atraso",
]


def normalizar_texto(texto: str) -> str:
    # BUG: não aplica Unicode NFC nem colapsa espaços internos
    return texto.strip()


def carregar_turma(caminho_csv: str | Path) -> list[dict]:
    """Versão legada com bugs de leitura e agrupamento de turma."""
    # BUG: usa utf-8 em vez de utf-8-sig (BOM corrompe cabeçalho)
    with Path(caminho_csv).open("r", encoding="utf-8", newline="") as arq:
        leitor = csv.reader(arq)
        cabecalho = next(leitor, None)
        if cabecalho != COLUNAS_ESPERADAS:
            raise ValueError("Cabeçalho inválido")

        alunos: dict[str, dict] = {}
        for linha in leitor:
            if not linha:
                continue
            # BUG: agrupa pelo nome bruto sem normalizar espaços/NFC/casefold
            nome = linha[0].strip()
            presencas = int(linha[1])
            total_aulas = int(linha[2])
            faltas_abonadas = int(linha[3] or 0)
            nota_rec = float(linha[4]) if linha[4].strip() else None
            codigo = linha[5].strip()
            nota = float(linha[6])
            peso = float(linha[7])
            # BUG: bool("false") e bool("0") avaliam como True!
            obrigatoria = bool(linha[8].strip())
            dias_atraso = int(linha[9] or 0)

            if nome not in alunos:
                alunos[nome] = {
                    "aluno": nome,
                    "presencas": presencas,
                    "total_aulas": total_aulas,
                    "faltas_abonadas": faltas_abonadas,
                    "nota_recuperacao": nota_rec,
                    "avaliacoes": [],
                }
            # BUG: não valida divergência de metadados nem códigos duplicados
            alunos[nome]["avaliacoes"].append(
                {
                    "codigo": codigo,
                    "nota": nota,
                    "peso": peso,
                    "obrigatoria": obrigatoria,
                    "dias_atraso": dias_atraso,
                }
            )
    return list(alunos.values())
