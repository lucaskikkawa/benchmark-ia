"""Leitura da grade de partidas por linha de ônibus e dos cancelamentos."""

from relogio import adiante, para_minutos


class ErroGrade(ValueError):
    """Linha inválida num arquivo; `linha` é o número 1-based e a mensagem contém "linha N"."""

    def __init__(self, mensagem: str, linha: int):
        super().__init__(f"linha {linha}: {mensagem}")
        self.linha = linha


def _conteudo(texto: str) -> str:
    """Remove o comentário (do primeiro '#' até o fim) e os espaços das pontas."""
    texto = texto.strip()
    return "" if texto.startswith("#") else texto


def expandir(item: str) -> set[int]:
    """Um item da grade: "HH:MM" ou a série "HH:MM-HH:MM/P" (de inicio, a cada P minutos,
    enquanto estiver ANTES de fim, no intervalo semiaberto [inicio, fim) que pode atravessar a
    meia-noite; P inteiro >= 1 só com dígitos ASCII). ValueError se inválido."""
    if "-" not in item:
        return {para_minutos(item)}
    faixa, sep, passo = item.partition("/")
    inicio, _, fim = faixa.partition("-")
    if not sep or not (passo.isascii() and passo.isdigit()) or int(passo) < 1:
        raise ValueError(f"série inválida: {item!r}")
    ini, fi, p = para_minutos(inicio), para_minutos(fim), int(passo)
    return {(ini + k) % 1440 for k in range(0, adiante(ini, fi) + 1, p)}


def ler_grade(linhas: list[str]) -> dict[str, list[int]]:
    """Cada linha: "<codigo>: HH:MM HH:MM ..." (código da linha de ônibus, ':' e horários
    separados por brancos; cada item como em `expandir`). Código sem espaços nas pontas e em MAIÚSCULAS ("l10" = "L10");
    o mesmo código pode aparecer em várias linhas (os horários se juntam). Comentários com '#'
    e linhas vazias são ignorados. Retorna {codigo: minutos distintos em ordem crescente}.
    Sem ':' , código vazio, nenhum horário ou horário inválido -> ErroGrade da linha.
    """
    grade: dict[str, set[int]] = {}
    for numero, linha in enumerate(linhas, start=1):
        texto = _conteudo(linha)
        if not texto:
            continue
        codigo, sep, horarios = texto.partition(":")
        codigo = codigo.strip()
        if not sep or not codigo or not horarios.split():
            raise ErroGrade("formato esperado '<codigo>: HH:MM ...'", numero)
        try:
            minutos = set().union(*(expandir(h) for h in horarios.split()))
        except ValueError as e:
            raise ErroGrade(str(e), numero) from None
        grade.setdefault(codigo, set()).update(minutos)
    return {codigo: sorted(minutos) for codigo, minutos in grade.items()}


def ler_cancelamentos(linhas: list[str]) -> list[tuple[str, int]]:
    """Cada linha: "<codigo> HH:MM" (código como em ler_grade, ou "*" = todas as linhas).
    Comentários e linhas vazias ignorados; outra coisa -> ErroGrade. Ordem do arquivo."""
    cancelamentos = []
    for numero, linha in enumerate(linhas, start=1):
        partes = _conteudo(linha).split()
        if not partes:
            continue
        if len(partes) != 2:
            raise ErroGrade("formato esperado '<codigo> HH:MM'", numero)
        try:
            cancelamentos.append((partes[0].upper(), para_minutos(partes[1])))
        except ValueError as e:
            raise ErroGrade(str(e), numero) from None
    return cancelamentos


def aplicar_cancelamentos(grade: dict[str, list[int]], cancelamentos) -> dict[str, list[int]]:
    """Nova grade sem os horários cancelados ("*" cancela o horário em todas as linhas).
    A grade recebida não é modificada; linhas que ficam sem horário continuam (lista vazia)."""
    fora: dict[str, set[int]] = {}
    for codigo, minuto in cancelamentos:
        fora.setdefault(codigo, set()).add(minuto)
    geral = set()
    return {codigo: [m for m in minutos if m not in geral and m not in fora.get(codigo, ())]
            for codigo, minutos in grade.items()}
