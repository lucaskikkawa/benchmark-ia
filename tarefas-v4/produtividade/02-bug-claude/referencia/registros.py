"""Leitura do CSV de devoluções."""

import csv
from datetime import date

COLUNAS = ("usuario", "tipo", "prevista", "devolucao")


class ErroRegistro(ValueError):
    """Linha inválida do CSV; `linha` é o número 1-based no arquivo (cabeçalho = linha 1)."""

    def __init__(self, mensagem: str, linha: int):
        super().__init__(f"linha {linha}: {mensagem}")
        self.linha = linha


def normalizar_usuario(nome: str) -> str:
    """Sem espaços nas pontas, espaços internos repetidos reduzidos a um, em minúsculas."""
    return " ".join(nome.split()).lower()


def ler_data(texto: str) -> date:
    """Data no formato brasileiro DD/MM/AAAA (dia e mês com 2 dígitos) -> date; ValueError se inválida."""
    partes = texto.strip().split("/")
    if len(partes) != 3 or [len(p) for p in partes] != [2, 2, 4] or not all(p.isdigit() for p in partes):
        raise ValueError(f"data inválida: {texto!r}")
    dia, mes, ano = (int(p) for p in partes)
    return date(ano, mes, dia)


def ler_devolucoes(linhas: list[str]) -> list[tuple[str, str, date, date | None]]:
    """Devoluções do CSV (separador ';', cabeçalho com as COLUNAS em qualquer ordem).

    Retorna tuplas (usuario_normalizado, tipo_em_minusculas, prevista, devolucao) na ordem do
    arquivo; devolucao vazia = livro ainda não devolvido (None). Linhas em branco são puladas.
    Cabeçalho sem alguma coluna -> ErroRegistro(linha=1); linha com campo faltando, usuário
    vazio ou data inválida -> ErroRegistro com o número da linha.
    """
    leitor = csv.reader(linhas, delimiter=";")
    cabecalho = [c.strip().lower() for c in next(leitor, [])]
    if any(c not in cabecalho for c in COLUNAS):
        raise ErroRegistro("cabeçalho sem colunas obrigatórias", 1)
    pos = {c: cabecalho.index(c) for c in COLUNAS}
    devolucoes = []
    for numero, campos in enumerate(leitor, start=2):
        if not any(c.strip() for c in campos):
            continue
        if len(campos) < len(cabecalho):
            raise ErroRegistro("campos faltando", numero)
        usuario = normalizar_usuario(campos[pos["usuario"]])
        if not usuario:
            raise ErroRegistro("usuário vazio", numero)
        try:
            prevista = ler_data(campos[pos["prevista"]])
            texto_dev = campos[pos["devolucao"]].strip()
            devolucao = ler_data(texto_dev) if texto_dev else None
        except ValueError as e:
            raise ErroRegistro(str(e), numero) from None
        devolucoes.append((usuario, campos[pos["tipo"]].strip().lower(), prevista, devolucao))
    return devolucoes
