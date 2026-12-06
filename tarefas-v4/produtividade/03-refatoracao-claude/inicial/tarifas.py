def gerar_relatorio(viagens):
    r = {}
    for v in viagens:
        c = v["cartao"]
        if c not in r:
            r[c] = [0, 0, None, 0, 0]
        x = r[c]
        if v["modo"] == "onibus":
            p = 500
        elif v["modo"] == "metro":
            p = 550
        elif v["modo"] == "trem":
            p = 550
        else:
            raise ValueError("modo invalido")
        if x[2] is not None and v["minuto"] - x[3] <= 120 and x[4] < 2:
            if x[2] == "onibus":
                p = p - 500
            elif x[2] == "metro":
                p = p - 550
            else:
                p = p - 550
            if p < 0:
                p = 0
            x[4] = x[4] + 1
        else:
            x[2] = v["modo"]
            x[3] = v["minuto"]
            x[4] = 0
        if v["tipo"] == "estudante":
            p = p // 2
        elif v["tipo"] == "idoso":
            p = 0
        elif v["tipo"] == "comum":
            pass
        else:
            raise ValueError("tipo invalido")
        x[0] = x[0] + p
        x[1] = x[1] + 1
    linhas = []
    for c in sorted(r):
        t = r[c][0]
        linhas.append(c + ": R$ " + str(t // 100) + "," + str(t % 100).zfill(2) + " (" + str(r[c][1]) + " viagens)")
    tot = 0
    for c in r:
        tot = tot + r[c][0]
    linhas.append("TOTAL: R$ " + str(tot // 100) + "," + str(tot % 100).zfill(2))
    return "\n".join(linhas)
