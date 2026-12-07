import sys


def main(argv):
    arq = None
    cartao = None
    formato = "texto"
    bloq = None
    acf = None
    saf = None
    i = 0
    while i < len(argv):
        if argv[i] == "--cartao":
            cartao = argv[i + 1]
            i += 2
        elif argv[i] == "--formato":
            formato = argv[i + 1]
            if formato != "texto" and formato != "csv":
                print("formato invalido", file=sys.stderr)
                return 2
            i += 2
        elif argv[i] == "--bloqueados":
            bloq = argv[i + 1]
            i += 2
        elif argv[i] == "--acumulado":
            acf = argv[i + 1]
            i += 2
        elif argv[i] == "--saida-acumulado":
            saf = argv[i + 1]
            i += 2
        else:
            arq = argv[i]
            i += 1
    b = set()
    ac = {}
    try:
        if acf:
            f = open(acf, encoding="utf-8-sig", newline="")
            als = f.read().splitlines()
            f.close()
            for l in als[1:]:
                if l.strip() == "":
                    continue
                p2 = l.split(";")
                if len(p2) != 2 or p2[0].strip() == "" or not p2[1].strip().isascii() or not p2[1].strip().isdigit():
                    print("erro: acumulado", file=sys.stderr)
                    return 2
                ac[p2[0].strip().upper()] = ac.get(p2[0].strip().upper(), 0) + int(p2[1].strip())
        if bloq:
            f = open(bloq, encoding="utf-8-sig", newline="")
            for l in f.read().splitlines():
                if l.strip() != "":
                    b.add(l.strip().upper())
            f.close()
        f = open(arq, encoding="utf-8-sig", newline="")
        txt = f.read()
        f.close()
    except OSError as e:
        print("erro: " + str(e), file=sys.stderr)
        return 2
    import csv
    ls = list(csv.reader(txt.splitlines(), delimiter=";"))
    if len(ls) == 0:
        print("erro: cabecalho", file=sys.stderr)
        return 2
    cab = []
    for c in ls[0]:
        cab.append(c.strip().lower())
    for c in ["cartao", "tipo", "modo", "horario"]:
        if c not in cab:
            print("erro: cabecalho", file=sys.stderr)
            return 2
    vs = []
    rej = []
    vistos = []
    n = 1
    for campos in ls[1:]:
        n = n + 1
        vazio = True
        for c in campos:
            if c.strip() != "":
                vazio = False
        if vazio:
            continue
        if len(campos) < len(cab):
            rej.append(n)
            continue
        c = campos[cab.index("cartao")].strip().upper()
        t = campos[cab.index("tipo")].strip().lower()
        m = campos[cab.index("modo")].strip().lower()
        h = campos[cab.index("horario")].strip()
        ok = True
        if len(h) != 5 or h[2] != ":" or not (h[:2] + h[3:]).isascii() or not (h[:2] + h[3:]).isdigit():
            ok = False
        else:
            mi = int(h[:2]) * 60 + int(h[3:])
            if int(h[:2]) > 23 or int(h[3:]) > 59:
                ok = False
        if not ok or c == "" or m not in ["onibus", "metro", "trem"] or t not in ["comum", "estudante", "idoso"]:
            rej.append(n)
            continue
        if c in b:
            rej.append(n)
            continue
        if [c, m, mi] in vistos:
            rej.append(n)
            continue
        vistos.append([c, m, mi])
        vs.append([c, t, m, mi])
    r = {}
    pm = {}
    for v in vs:
        if v[0] not in r:
            r[v[0]] = [0, 0, None, 0, 0, None, 0, 0, ac.get(v[0], 0)]
        x = r[v[0]]
        if v[2] == "onibus":
            p = 500
        else:
            p = 550
        if (v[3] >= 360 and v[3] < 540) or (v[3] >= 1020 and v[3] < 1200):
            p = p + (p * 10 + 99) // 100
        elif v[3] < 300:
            p = p - p * 20 // 100
        cheio = p
        if x[2] is not None and v[3] - x[3] <= 120 and x[4] < 2 and v[2] != x[5]:
            p = p - x[2]
            if p < 0:
                p = 0
            x[4] = x[4] + 1
            x[7] = x[7] + 1
        else:
            x[2] = p
            x[3] = v[3]
            x[4] = 0
        x[5] = v[2]
        if v[1] == "estudante":
            p = p // 2
            cheio = cheio // 2
        elif v[1] == "idoso":
            p = 0
            cheio = 0
        if x[8] + x[0] + p > 2000:
            p = 2000 - x[8] - x[0]
            if p < 0:
                p = 0
        x[0] = x[0] + p
        x[1] = x[1] + 1
        x[6] = x[6] + cheio - p
        if cartao is None or v[0] == cartao.strip().upper():
            pm[v[2]] = pm.get(v[2], 0) + p
    if saf:
        sa = "cartao;pago\n"
        for k in sorted(set(ac) | set(r)):
            sa = sa + k + ";" + str(ac.get(k, 0) + (r[k][0] if k in r else 0)) + "\n"
        f = open(saf, "w", encoding="utf-8", newline="")
        f.write(sa)
        f.close()
    if cartao is not None:
        r2 = {}
        for k in r:
            if k == cartao.strip().upper():
                r2[k] = r[k]
        r = r2
    if formato == "csv":
        out = "cartao;total;viagens;integracoes;economia\n"
        for k in sorted(r):
            out = out + k + ";" + str(r[k][0]) + ";" + str(r[k][1]) + ";" + str(r[k][7]) + ";" + str(r[k][6]) + "\n"
        sys.stdout.write(out)
    else:
        tot = 0
        for k in sorted(r):
            t = r[k][0]
            tot = tot + t
            if t == 0:
                s = "isento"
            else:
                s = "R$ " + str(t // 100) + "," + str(t % 100).zfill(2)
            e = r[k][6]
            print(k + ": " + s + " (" + str(r[k][1]) + " viagens, " + str(r[k][7]) + " integrações, economia R$ "
                  + str(e // 100) + "," + str(e % 100).zfill(2) + ")")
        print("TOTAL: R$ " + str(tot // 100) + "," + str(tot % 100).zfill(2))
        if len(pm) > 0:
            partes = []
            for k in sorted(pm):
                partes.append(k + " R$ " + str(pm[k] // 100) + "," + str(pm[k] % 100).zfill(2))
            print("MODOS: " + "; ".join(partes))
        if len(rej) > 0:
            print("REJEITADAS: linhas " + ", ".join([str(z) for z in rej]))
    if len(rej) > 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
