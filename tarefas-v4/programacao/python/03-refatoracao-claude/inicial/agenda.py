import sys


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
            t = " ".join(f[1].split())
            d = f[2].strip()
            h1 = f[3].strip()
            h2 = f[4].strip()
            s = f[5].strip()
            if i == "" or t == "" or d == "" or s == "":
                out.append("ERRO formato")
                continue
            if i.casefold() in ev:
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
                if e[2] == d and e[5].casefold() == s.casefold() and m1 < e[4] and e[3] < m2:
                    conflito = e[0]
                    break
            if conflito is not None:
                out.append("ERRO conflito com " + conflito)
                continue
            ev[i.casefold()] = [i, t, d, m1, m2, s]
            out.append("OK " + i)
        elif op == "DEL":
            if len(p) < 2 or p[1].strip().casefold() not in ev:
                out.append("ERRO inexistente")
                continue
            del ev[p[1].strip().casefold()]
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
        elif op == "MOVE":
            if len(p) < 2:
                out.append("ERRO formato")
                continue
            f = p[1].split(";")
            if len(f) != 5:
                out.append("ERRO formato")
                continue
            i = f[0].strip()
            d = f[1].strip()
            h1 = f[2].strip()
            h2 = f[3].strip()
            s = f[4].strip()
            if i == "" or d == "" or s == "":
                out.append("ERRO formato")
                continue
            if i.casefold() not in ev:
                out.append("ERRO inexistente")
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
                if k != i.casefold() and e[2] == d and e[5].casefold() == s.casefold() and m1 < e[4] and e[3] < m2:
                    conflito = e[0]
                    break
            if conflito is not None:
                out.append("ERRO conflito com " + conflito)
                continue
            ev[i.casefold()] = [ev[i.casefold()][0], ev[i.casefold()][1], d, m1, m2, s]
            out.append("OK " + i)
        elif op == "LIVRE":
            if len(p) < 2:
                out.append("ERRO formato")
                continue
            f = p[1].split(";")
            if len(f) != 2:
                out.append("ERRO formato")
                continue
            d = f[0].strip()
            s = f[1].strip()
            if d == "" or s == "":
                out.append("ERRO formato")
                continue
            ocup = []
            for k in ev:
                e = ev[k]
                if e[2] == d and e[5].casefold() == s.casefold():
                    a = max(e[3], 480)
                    b = min(e[4], 1320)
                    if a < b:
                        ocup.append((a, b))
            ocup.sort()
            t = 480
            livres = []
            for a, b in ocup:
                if a > t:
                    livres.append((t, a))
                if b > t:
                    t = b
            if t < 1320:
                livres.append((t, 1320))
            if len(livres) == 0:
                out.append("(lotado)")
            for a, b in livres:
                x = str(a // 60).zfill(2) + ":" + str(a % 60).zfill(2)
                y = str(b // 60).zfill(2) + ":" + str(b % 60).zfill(2)
                out.append(x + "-" + y)
        elif op == "OCUP":
            if len(p) < 2:
                out.append("ERRO formato")
                continue
            f = p[1].split(";")
            if len(f) != 2:
                out.append("ERRO formato")
                continue
            d = f[0].strip()
            s = f[1].strip()
            if d == "" or s == "":
                out.append("ERRO formato")
                continue
            m = 0
            for k in ev:
                e = ev[k]
                if e[2] == d and e[5].casefold() == s.casefold():
                    a = max(e[3], 480)
                    b = min(e[4], 1320)
                    if a < b:
                        m = m + b - a
            h = (m * 10 + 30) // 60
            out.append("OCUP " + str(h // 10) + "." + str(h % 10) + "h")
        else:
            out.append("ERRO comando")
    return out


def main(argv):
    if len(argv) != 1:
        print("uso: python agenda.py COMANDOS.txt", file=sys.stderr)
        return 2
    try:
        f = open(argv[0], encoding="utf-8-sig")
        linhas = f.read().splitlines()
        f.close()
    except OSError as e:
        print("erro: " + str(e), file=sys.stderr)
        return 2
    r = processar(linhas)
    erro = False
    for x in r:
        print(x)
        if x.startswith("ERRO"):
            erro = True
    if erro:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
