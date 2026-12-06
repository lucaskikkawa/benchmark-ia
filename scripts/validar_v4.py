#!/usr/bin/env python3
"""Valida as tarefas v4 (tarefas-v4/**/meta.yaml) em Docker, como o runner as roda.

Para cada tarefa: checa a estrutura (arquivos, meta.yaml, rubrica.yaml) e roda o
comando_teste em `--network none` duas vezes: inicial+referencia+testes_ocultos (deve
passar 100%) e inicial+testes_ocultos (deve falhar se inicial_deve_falhar).

Uso:
  scripts/validar_v4.py [-j N] [--raiz PASTA] [--saida PASTA] [filtro ...]
    filtro  substring do caminho relativo da tarefa (qualquer um casa)
    -j N    tarefas em paralelo (padrão 4)
    --raiz  pasta com as tarefas (padrão tarefas-v4/ do repositório)
    --saida onde gravar validacao-v4.json/.md (padrão notas/v4/)
Variáveis: DOCKER (padrão "sudo docker").
Exit code 1 se alguma tarefa der ERR.
"""
import argparse, json, os, re, shlex, shutil, subprocess, sys, time, uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent
CACHE = Path("/workspace/benchmark-ia/.motor/cria-testes-v4-cache/validar")
DOCKER = shlex.split(os.environ.get("DOCKER", "sudo docker"))

CMD_PY = "python -m pytest -q -p no:cacheprovider testes_ocultos"
LINGUAGENS = {  # linguagem -> (imagem, comando_teste)
    "python": ("bench-v4-python", CMD_PY),
    "sql": ("bench-v4-python", CMD_PY),
    "js-ts": ("bench-v4-node", 'node --test "testes_ocultos/**/*.test.ts"'),
    "csharp": ("bench-v4-dotnet", "dotnet test testes_ocultos/Testes.csproj --nologo"),
}
META_CHAVES = ["tipo", "trilha", "linguagem", "autor", "revisor", "revisao", "timeout_min", "imagem",
               "comando_teste", "arquivos_solucao", "inicial_deve_falhar", "n_testes"]
AUTORES = {"claude", "codex", "gemini"}
RUBRICA_IDS_SUGERIDOS = {"legibilidade", "erros_bordas", "idiomatico", "manutenibilidade", "documentacao_instrucoes"}
IGNORAR = shutil.ignore_patterns("bin", "obj", "__pycache__", ".pytest_cache", "node_modules")


def checa_estrutura(t, rel):
    """Devolve (erros, meta)."""
    e = []
    for f in ["enunciado.md", "rubrica.yaml", "meta.yaml"]:
        if not (t / f).is_file(): e.append(f"falta {f}")
    for d in ["inicial", "referencia", "testes_ocultos"]:
        if not (t / d).is_dir(): e.append(f"falta {d}/")
    if (t / "enunciado.md").is_file() and not (t / "enunciado.md").read_text().strip():
        e.append("enunciado.md vazio")
    try:
        m = yaml.safe_load((t / "meta.yaml").read_text()) or {}
    except Exception as x:
        return e + [f"meta.yaml inválido: {x}"], {}
    if not isinstance(m, dict):
        return e + ["meta.yaml não é um mapa"], {}
    falta = [k for k in META_CHAVES if k not in m]
    if falta: e.append("meta sem chaves: " + ", ".join(falta))
    ling = m.get("linguagem")
    if ling not in LINGUAGENS:
        e.append(f"linguagem inválida: {ling!r}")
    else:
        img, cmd = LINGUAGENS[ling]
        if m.get("imagem") != img: e.append(f"imagem {m.get('imagem')!r} != {img}")
        if m.get("comando_teste") != cmd: e.append(f"comando_teste diferente do padrão: {m.get('comando_teste')!r}")
    partes = rel.parts
    if partes[0] in ("produtividade", "programacao"):
        if m.get("trilha") != partes[0]: e.append(f"trilha {m.get('trilha')!r} != pasta {partes[0]}")
        if partes[0] == "produtividade" and ling != "python": e.append("produtividade deve ser python")
        if partes[0] == "programacao" and len(partes) > 2 and partes[1] != ling:
            e.append(f"linguagem {ling!r} != pasta {partes[1]}")
    if m.get("autor") not in AUTORES: e.append(f"autor inválido: {m.get('autor')!r}")
    tipo = str(m.get("tipo", ""))
    if not re.fullmatch(r"\d\d-[a-z0-9-]+", tipo) or not t.name.startswith(tipo[:2]):
        e.append(f"tipo {tipo!r} não bate com a pasta {t.name}")
    tm = m.get("timeout_min")
    if not isinstance(tm, (int, float)) or isinstance(tm, bool) or tm <= 0: e.append(f"timeout_min inválido: {tm!r}")
    n = m.get("n_testes")
    if not isinstance(n, int) or isinstance(n, bool) or n < 8: e.append(f"n_testes inválido (>= 8): {n!r}")
    if not isinstance(m.get("inicial_deve_falhar"), bool): e.append("inicial_deve_falhar deve ser true/false")
    arqs = m.get("arquivos_solucao")
    if not isinstance(arqs, list) or not arqs:
        e.append("arquivos_solucao deve ser lista não vazia")
    else:
        for a in arqs:
            if not any((t / d / str(a)).exists() for d in ("referencia", "inicial")):
                e.append(f"arquivo_solucao {a} não está em referencia/ nem inicial/")
    if ling == "csharp":
        if not (t / "inicial" / "Solucao.csproj").is_file(): e.append("falta inicial/Solucao.csproj")
        if not (t / "testes_ocultos" / "Testes.csproj").is_file(): e.append("falta testes_ocultos/Testes.csproj")
    if ling in ("python", "sql") and not (t / "testes_ocultos" / "conftest.py").is_file():
        e.append("falta testes_ocultos/conftest.py")
    e += checa_rubrica(t / "rubrica.yaml")
    return e, m


def checa_rubrica(p):
    if not p.is_file(): return []
    try:
        r = yaml.safe_load(p.read_text())
    except Exception as x:
        return [f"rubrica.yaml inválida: {x}"]
    itens = r.get("itens") if isinstance(r, dict) else None
    if not isinstance(itens, list): return ["rubrica sem lista 'itens'"]
    e = []
    if len(itens) != 5: e.append(f"rubrica com {len(itens)} itens (deve ter 5)")
    ids = []
    for i, it in enumerate(itens):
        if not isinstance(it, dict):
            e.append(f"rubrica item {i} não é mapa"); continue
        chaves = {str(k) for k in it}
        if chaves != {"id", "criterio", "0", "1", "2"}:
            e.append(f"rubrica item {i} chaves {sorted(chaves)} (esperado id, criterio, 0, 1, 2)")
        for k in it:
            if not str(it[k] if it[k] is not None else "").strip(): e.append(f"rubrica item {i} '{k}' vazio")
        ids.append(it.get("id"))
    if len(set(ids)) != len(ids): e.append("rubrica com ids repetidos")
    return e


def conta_testes(saida):
    """(passados, total) do pytest, node --test ou dotnet test; (None, None) se não achar."""
    m = re.findall(r"Passed:\s*(\d+), Skipped:\s*(\d+), Total:\s*(\d+)", saida)  # dotnet (pode ter vários dll)
    if m:
        return sum(int(a) for a, _, _ in m), sum(int(c) for _, _, c in m)
    tn, pn = re.search(r"^ℹ tests (\d+)", saida, re.M), re.search(r"^ℹ pass (\d+)", saida, re.M)  # node --test
    if tn and pn:
        return int(pn.group(1)), int(tn.group(1))
    linhas = [l for l in saida.splitlines() if re.search(r"\b(passed|failed|errors?|no tests ran)\b.* in [\d.]+s", l)]
    if linhas:  # pytest: "3 failed, 7 passed, 1 error in 0.12s"
        c = {k: int(v) for v, k in re.findall(r"(\d+) (passed|failed|errors?|skipped|xfailed|xpassed)", linhas[-1])}
        err = c.get("error", 0) + c.get("errors", 0)
        if "collected" not in saida and err and not c.get("passed") and not c.get("failed"):
            return 0, None  # erro de coleta: total desconhecido
        return c.get("passed", 0), sum(c.values())
    return None, None


def roda(t, meta, com_ref, rel):
    nome = f"{re.sub(r'[^A-Za-z0-9]+', '-', str(rel)).strip('-')}-{'ref' if com_ref else 'ini'}-{uuid.uuid4().hex[:8]}"
    d = CACHE / nome
    d.mkdir(parents=True)
    try:
        for sub in (["inicial", "referencia"] if com_ref else ["inicial"]):
            if (t / sub).is_dir(): shutil.copytree(t / sub, d, dirs_exist_ok=True, ignore=IGNORAR)
        shutil.copytree(t / "testes_ocultos", d / "testes_ocultos", dirs_exist_ok=True, ignore=IGNORAR)
        os.chmod(d, 0o777)  # o container escreve bin/obj/__pycache__; roda com o mesmo uid do host
        cont = "bench-v4-val-" + uuid.uuid4().hex[:12]
        cmd = DOCKER + ["run", "--rm", "--name", cont, "--network", "none", "--memory", "2g", "--cpus", "2",
                        "--user", f"{os.getuid()}:{os.getgid()}", "-v", f"{d}:/work", "-w", "/work",
                        meta["imagem"], "sh", "-c", meta["comando_teste"]]
        limite = float(meta["timeout_min"]) * 60 + 120
        t0 = time.time()
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=limite)
            rc, saida = r.returncode, r.stdout + r.stderr
        except subprocess.TimeoutExpired as x:
            subprocess.run(DOCKER + ["kill", cont], capture_output=True)
            rc = "timeout"
            saida = (x.stdout or b"").decode(errors="replace") if isinstance(x.stdout, bytes) else (x.stdout or "")
        seg = round(time.time() - t0, 1)
        p, tot = conta_testes(saida)
        cauda = "\n".join(saida.strip().splitlines()[-15:])
        return {"rc": rc, "passados": p, "total": tot, "seg": seg, "cauda": cauda}
    finally:
        shutil.rmtree(d, ignore_errors=True)
        if d.exists():  # sobrou algo com dono do container: limpa por dentro dele
            subprocess.run(DOCKER + ["run", "--rm", "-v", f"{CACHE}:/c", "alpine:3.21", "rm", "-rf", f"/c/{nome}"],
                           capture_output=True)


def valida(t, raiz):
    rel = t.relative_to(raiz)
    erros, meta = checa_estrutura(t, rel)
    out = {"tarefa": str(rel), "erros": erros, "ref": None, "inicial": None}
    pode_rodar = meta.get("linguagem") in LINGUAGENS and isinstance(meta.get("timeout_min"), (int, float)) \
        and (t / "testes_ocultos").is_dir()
    if pode_rodar:
        img, cmd = LINGUAGENS[meta["linguagem"]]
        meta = {**meta, "imagem": meta.get("imagem") or img, "comando_teste": meta.get("comando_teste") or cmd}
        ref = out["ref"] = roda(t, meta, True, rel)
        if ref["rc"] != 0:
            erros.append(f"referência falha (rc={ref['rc']}, {ref['passados']}/{ref['total']})")
        elif ref["total"] is not None and ref["passados"] != ref["total"]:
            erros.append(f"referência não passa 100% ({ref['passados']}/{ref['total']})")
        if ref["total"] is not None and isinstance(meta.get("n_testes"), int) and ref["total"] != meta["n_testes"]:
            erros.append(f"n_testes={meta['n_testes']} mas a referência rodou {ref['total']} testes")
        ini = out["inicial"] = roda(t, meta, False, rel)
        if meta.get("inicial_deve_falhar", True) and ini["rc"] == 0:
            erros.append(f"inicial passa nos testes (deveria falhar; {ini['passados']}/{ini['total']})")
    else:
        erros.append("não rodou os testes (meta/estrutura incompletas)")
    out["ok"] = not erros
    return out


def fmt(r):
    if not r: return "-"
    pt = f"{r['passados']}/{r['total']}" if r["total"] is not None else (f"{r['passados']}/?" if r["passados"] is not None else "?")
    return f"{pt} rc={r['rc']} {r['seg']}s"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("filtros", nargs="*")
    ap.add_argument("-j", type=int, default=4)
    ap.add_argument("--raiz", type=Path, default=REPO / "tarefas-v4")
    ap.add_argument("--saida", type=Path, default=REPO / "notas" / "v4")
    a = ap.parse_args()
    raiz = a.raiz.resolve()
    tarefas = sorted(p.parent for p in raiz.rglob("meta.yaml")
                     if not any(x.startswith("_") for x in p.parent.relative_to(raiz).parts))
    if a.filtros:
        tarefas = [t for t in tarefas if any(f in str(t.relative_to(raiz)) for f in a.filtros)]
    if not tarefas:
        print(f"nenhuma tarefa em {raiz}" + (f" com filtros {a.filtros}" if a.filtros else ""), file=sys.stderr)
        return 2
    CACHE.mkdir(parents=True, exist_ok=True)
    res = []
    with ThreadPoolExecutor(max(1, a.j)) as ex:
        futs = {ex.submit(valida, t, raiz): t for t in tarefas}
        for f in as_completed(futs):
            try:
                r = f.result()
            except Exception as x:
                r = {"tarefa": str(futs[f].relative_to(raiz)), "erros": [f"exceção: {x!r}"], "ref": None, "inicial": None, "ok": False}
            res.append(r)
            print(f"{'OK ' if r['ok'] else 'ERR'} {r['tarefa']}  ref {fmt(r['ref'])} | inicial {fmt(r['inicial'])}"
                  + ("" if r["ok"] else "  -> " + "; ".join(r["erros"])), flush=True)
    res.sort(key=lambda r: r["tarefa"])
    n_err = sum(not r["ok"] for r in res)
    a.saida.mkdir(parents=True, exist_ok=True)
    quando = time.strftime("%Y-%m-%d %H:%M:%S")
    (a.saida / "validacao-v4.json").write_text(json.dumps(
        {"quando": quando, "raiz": str(raiz), "filtros": a.filtros, "ok": len(res) - n_err, "err": n_err, "tarefas": res},
        indent=1, ensure_ascii=False) + "\n")
    md = [f"# Validação v4 — {quando}", "", f"Raiz: `{raiz}`" + (f" · filtros: {a.filtros}" if a.filtros else ""),
          f"**{len(res) - n_err} OK, {n_err} ERR** de {len(res)} tarefas.", "",
          "| tarefa | status | referência | só inicial | erros |", "|---|---|---|---|---|"]
    for r in res:
        erros = "<br>".join(e.replace("|", "\\|") for e in r["erros"])
        md.append(f"| {r['tarefa']} | {'OK' if r['ok'] else 'ERR'} | {fmt(r['ref'])} | {fmt(r['inicial'])} | {erros} |")
    (a.saida / "validacao-v4.md").write_text("\n".join(md) + "\n")
    print(f"\n{len(res) - n_err} OK, {n_err} ERR -> {a.saida / 'validacao-v4.md'}")
    return 1 if n_err else 0


if __name__ == "__main__":
    sys.exit(main())
