"""Etapa 3: agregação por cartão e relatório em texto."""


def formatar_reais(centavos: int) -> str:
    """1205 -> 'R$ 12,05'; 0 -> 'R$ 0,00'."""
    return f"R$ {centavos // 100},{centavos % 100:02d}"


def resumir(cobrancas: list[dict]) -> dict[str, dict]:
    """{cartao: {"total", "viagens", "integracoes", "economia"}} a partir das cobranças;
    economia = soma de "cheio" - total."""
    resumo: dict[str, dict] = {}
    for c in cobrancas:
        r = resumo.setdefault(c["cartao"], {"total": 0, "viagens": 0, "integracoes": 0, "economia": 0})
        r["total"] += c["valor"]
        r["economia"] += c["cheio"] - c["valor"]
        r["viagens"] += 1
        r["integracoes"] += c["integracao"]
    return resumo


def totais_por_modo(cobrancas: list[dict]) -> dict[str, int]:
    """{modo: soma dos valores} só dos modos que aparecem nas cobranças."""
    por_modo: dict[str, int] = {}
    for c in cobrancas:
        por_modo[c["modo"]] = por_modo.get(c["modo"], 0) + c["valor"]
    return por_modo


def gerar_csv(cobrancas: list[dict]) -> str:
    """Cabeçalho "cartao;total;viagens;integracoes;economia" e uma linha por cartão (ordem
    crescente), valores em centavos; cada linha termina com "\\n"."""
    resumo = resumir(cobrancas)
    linhas = ["cartao;total;viagens;integracoes;economia"]
    for cartao in sorted(resumo):
        r = resumo[cartao]
        linhas.append(f"{cartao};{r['total']};{r['viagens']};{r['integracoes']};{r['economia']}")
    return "\n".join(linhas) + "\n"


def gerar_relatorio(cobrancas: list[dict], rejeitadas: list[int]) -> str:
    """Linhas por cartão em ordem crescente, TOTAL, MODOS (se houver cobranças) e REJEITADAS
    (se houver); unidas por "\\n", sem "\\n" no fim."""
    resumo = resumir(cobrancas)
    linhas = []
    for cartao in sorted(resumo):
        r = resumo[cartao]
        valor = "isento" if r["total"] == 0 else formatar_reais(r["total"])
        linhas.append(f"{cartao}: {valor} ({r['viagens']} viagens, {r['integracoes']} integrações, "
                      f"economia {formatar_reais(r['economia'])})")
    linhas.append(f"TOTAL: {formatar_reais(sum(r['total'] for r in resumo.values()))}")
    por_modo = totais_por_modo(cobrancas)
    if por_modo:
        linhas.append("MODOS: " + "; ".join(f"{m} {formatar_reais(v)}" for m, v in sorted(por_modo.items())))
    if rejeitadas:
        linhas.append("REJEITADAS: linhas " + ", ".join(str(n) for n in rejeitadas))
    return "\n".join(linhas)


def gerar_acumulado(pago_antes: dict[str, int], cobrancas: list[dict]) -> str:
    """"cartao;pago" e uma linha por cartão de `pago_antes` ou das cobranças (ordem crescente) com
    pago_antes + total cobrado agora; cada linha termina com "\n"."""
    pago = dict(pago_antes)
    for c in cobrancas:
        pago[c["cartao"]] = pago.get(c["cartao"], 0) + c["valor"]
    return "cartao;pago\n" + "".join(f"{cartao};{pago[cartao]}\n" for cartao in sorted(pago))
