def processar(comandos):
    ev = {}
    out = []
    for c in comandos:
        p = c.strip().split(" ", 1)
        op = p[0].upper()
        if op == "":
            continue
        if op == "ADD":
            if len(p) < 2:
                out.append("ERRO formato")
                continue
            f = p[1].split(";")
            if len(f) != 6:
                out.append("ERRO formato")
                continue
            i = f[0].strip()
            t = f[1].strip()
            d = f[2].strip()
            h1 = f[3].strip()
            h2 = f[4].strip()
            s = f[5].strip()
            if i == "" or t == "" or d == "" or s == "":
                out.append("ERRO formato")
                continue
            if i in ev:
                out.append("ERRO id duplicado " + i)
                continue
            ok = True
            for h in (h1, h2):
                if len(h) != 5 or h[2] != ":" or not h[:2].isdigit() or not h[3:].isdigit():
                    ok = False
                elif int(h[:2]) > 23 or int(h[3:]) > 59:
                    ok = False
            if not ok:
                out.append("ERRO horario")
                continue
            m1 = int(h1[:2]) * 60 + int(h1[3:])
            m2 = int(h2[:2]) * 60 + int(h2[3:])
            if m2 <= m1:
                out.append("ERRO horario")
                continue
            conflito = None
            for k in ev:
                e = ev[k]
                if e[2] == d and e[5] == s and m1 < e[4] and e[3] < m2:
                    conflito = k
                    break
            if conflito is not None:
                out.append("ERRO conflito com " + conflito)
                continue
            ev[i] = [i, t, d, m1, m2, s]
            out.append("OK " + i)
        elif op == "DEL":
            if len(p) < 2 or p[1].strip() not in ev:
                out.append("ERRO inexistente")
                continue
            del ev[p[1].strip()]
            out.append("OK")
        elif op == "LIST":
            d = None
            if len(p) > 1 and p[1].strip() != "":
                d = p[1].strip()
            sel = []
            for k in ev:
                if d is None or ev[k][2] == d:
                    sel.append(ev[k])
            sel.sort(key=lambda e: (e[2], e[3], e[0]))
            if len(sel) == 0:
                out.append("(vazio)")
            for e in sel:
                a = str(e[3] // 60).zfill(2) + ":" + str(e[3] % 60).zfill(2)
                b = str(e[4] // 60).zfill(2) + ":" + str(e[4] % 60).zfill(2)
                out.append(e[2] + " " + a + "-" + b + " " + e[5] + " " + e[1])
        else:
            out.append("ERRO comando")
    return out
