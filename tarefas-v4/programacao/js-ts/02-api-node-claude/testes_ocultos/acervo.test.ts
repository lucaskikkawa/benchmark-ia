import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import type { AddressInfo } from "node:net";
import type { Server } from "node:http";
import { criarServidor } from "../servidor.ts";

// ---- utilitários --------------------------------------------------------------------

function pastaTemporaria(): { dir: string; limpar: () => void } {
  const dir = mkdtempSync(join(import.meta.dirname, "tmp-"));
  return { dir, limpar: () => rmSync(dir, { recursive: true, force: true }) };
}

type Resposta = { status: number; headers: Headers; texto: string; json: any };

async function iniciar(opcoes?: { arquivo?: string }) {
  const servidor: Server = await criarServidor(opcoes);
  await new Promise<void>((ok) => servidor.listen(0, "127.0.0.1", ok));
  const { port } = servidor.address() as AddressInfo;
  const req = async (metodo: string, caminho: string, corpo?: unknown, extra: Record<string, string> = {}, bruto?: string): Promise<Resposta> => {
    const temCorpo = corpo !== undefined || bruto !== undefined;
    const r = await fetch(`http://127.0.0.1:${port}${caminho}`, {
      method: metodo,
      headers: { ...(temCorpo ? { "content-type": "application/json" } : {}), ...extra },
      body: bruto ?? (corpo !== undefined ? JSON.stringify(corpo) : undefined),
    });
    const texto = await r.text();
    return { status: r.status, headers: r.headers, texto, json: texto ? JSON.parse(texto) : undefined };
  };
  const fechar = () => new Promise<void>((ok) => { servidor.closeAllConnections(); servidor.close(() => ok()); });
  return { req, fechar };
}

const CORTICO = { titulo: "O Cortiço", autor: "Aluísio Azevedo", ano: 1890 };
const lerArquivo = (arquivo: string) => JSON.parse(readFileSync(arquivo, "utf8"));

// ---- integração: servidor HTTP -------------------------------------------------------

test("criar e obter livro com ETag e Location", async () => {
  const s = await iniciar();
  try {
    const r = await s.req("POST", "/livros", { titulo: "  O Cortiço ", autor: " Aluísio Azevedo", ano: 1890 });
    assert.equal(r.status, 201);
    assert.equal(r.headers.get("location"), "/livros/1");
    assert.equal(r.headers.get("etag"), '"1"');
    assert.match(r.headers.get("content-type") ?? "", /^application\/json/);
    assert.deepEqual(r.json, { id: 1, titulo: "O Cortiço", autor: "Aluísio Azevedo", ano: 1890, disponivel: true, leitor: null });
    const g = await s.req("GET", "/livros/1");
    assert.equal(g.status, 200);
    assert.equal(g.headers.get("etag"), '"1"');
    assert.deepEqual(g.json, r.json);
    const sem = await s.req("POST", "/livros", { titulo: "Sem ano", autor: "X" });
    assert.equal(sem.json.ano, null);
  } finally { await s.fechar(); }
});

test("validação do POST e duplicados", async () => {
  const s = await iniciar();
  try {
    const invalidos: unknown[] = [{ autor: "X" }, { titulo: "  ", autor: "X" }, { titulo: "T", autor: 5 },
      { titulo: "T", autor: "X", ano: "1890" }, { titulo: "T", autor: "X", ano: 18.5 }, [CORTICO], "texto", null];
    for (const corpo of invalidos) {
      const r = await s.req("POST", "/livros", corpo);
      assert.equal(r.status, 400, JSON.stringify(corpo));
      assert.equal(typeof r.json.erro, "string");
    }
    assert.equal((await s.req("POST", "/livros", undefined, {}, "{nao é json")).status, 400);
    assert.equal((await s.req("POST", "/livros", CORTICO)).status, 201);
    const dup = await s.req("POST", "/livros", { titulo: " o cortiço", autor: "ALUÍSIO AZEVEDO " });
    assert.equal(dup.status, 409);
    assert.equal(typeof dup.json.erro, "string");
    const outro = await s.req("POST", "/livros", { titulo: "O Cortiço", autor: "Outro" });
    assert.equal(outro.json.id, 2);
  } finally { await s.fechar(); }
});

test("PATCH parcial, versões e ordem de erros 404/412/400/409", async () => {
  const s = await iniciar();
  try {
    await s.req("POST", "/livros", CORTICO);
    await s.req("POST", "/livros", { titulo: "Iracema", autor: "José de Alencar", ano: 1865 });
    const p = await s.req("PATCH", "/livros/2", { ano: null }, { "If-Match": '"1"' });
    assert.equal(p.status, 200);
    assert.equal(p.headers.get("etag"), '"2"');
    assert.deepEqual(p.json, { id: 2, titulo: "Iracema", autor: "José de Alencar", ano: null, disponivel: true, leitor: null });
    assert.equal((await s.req("PATCH", "/livros/9", { foo: 1 }, { "If-Match": '"7"' })).status, 404);
    assert.equal((await s.req("PATCH", "/livros/2", { foo: 1 }, { "If-Match": '"1"' })).status, 412);
    assert.equal((await s.req("PATCH", "/livros/2", { titulo: "x", extra: 1 })).status, 400);
    assert.equal((await s.req("PATCH", "/livros/2", {})).status, 400);
    assert.equal((await s.req("PATCH", "/livros/2", { titulo: "o cortiço", autor: "aluísio azevedo" }, { "If-Match": '"2"' })).status, 409);
    assert.equal((await s.req("PATCH", "/livros/1", { titulo: " O CORTIÇO " })).status, 200); // o próprio livro não conta
    const g = await s.req("GET", "/livros/2");
    assert.equal(g.headers.get("etag"), '"2"');
    assert.equal(g.json.titulo, "Iracema");
    assert.equal((await s.req("GET", "/livros/1")).headers.get("etag"), '"2"');
  } finally { await s.fechar(); }
});

test("DELETE com If-Match, livro emprestado e id não reaproveitado", async () => {
  const s = await iniciar();
  try {
    await s.req("POST", "/livros", CORTICO);
    await s.req("POST", "/livros", { titulo: "Iracema", autor: "José de Alencar" });
    await s.req("POST", "/livros/1/emprestimo", { leitor: "Ana" });
    assert.equal((await s.req("DELETE", "/livros/1", undefined, { "If-Match": '"1"' })).status, 412);
    assert.equal((await s.req("DELETE", "/livros/1")).status, 409);
    assert.equal((await s.req("DELETE", "/livros/2", undefined, { "If-Match": "1" })).status, 412);
    const d = await s.req("DELETE", "/livros/2", undefined, { "If-Match": '"1"' });
    assert.equal(d.status, 204);
    assert.equal(d.texto, "");
    assert.equal((await s.req("GET", "/livros/2")).status, 404);
    assert.equal((await s.req("DELETE", "/livros/2")).status, 404);
    assert.equal((await s.req("POST", "/livros", { titulo: "Iracema", autor: "José de Alencar" })).json.id, 3);
  } finally { await s.fechar(); }
});

test("empréstimos: limite por leitor, devolução e versões", async () => {
  const s = await iniciar();
  try {
    for (const t of ["A", "B", "C", "D"]) await s.req("POST", "/livros", { titulo: t, autor: "X" });
    const e = await s.req("POST", "/livros/1/emprestimo", { leitor: "  Ana  " });
    assert.equal(e.status, 200);
    assert.equal(e.headers.get("etag"), '"2"');
    assert.deepEqual(e.json, { id: 1, titulo: "A", autor: "X", ano: null, disponivel: false, leitor: "Ana" });
    assert.equal((await s.req("POST", "/livros/1/emprestimo", { leitor: "Bia" })).status, 409);
    assert.equal((await s.req("POST", "/livros/2/emprestimo", { leitor: "" })).status, 400);
    assert.equal((await s.req("POST", "/livros/9/emprestimo", { leitor: "" })).status, 404);
    assert.equal((await s.req("POST", "/livros/2/emprestimo", { leitor: "ANA" })).status, 200);
    assert.equal((await s.req("POST", "/livros/3/emprestimo", { leitor: "ana" })).status, 409);
    const dev = await s.req("DELETE", "/livros/1/emprestimo");
    assert.equal(dev.status, 200);
    assert.equal(dev.headers.get("etag"), '"3"');
    assert.deepEqual([dev.json.disponivel, dev.json.leitor], [true, null]);
    assert.equal((await s.req("DELETE", "/livros/1/emprestimo")).status, 409);
    assert.equal((await s.req("POST", "/livros/3/emprestimo", { leitor: "ana" })).status, 200);
  } finally { await s.fechar(); }
});

test("listagem: filtros, ordem, paginação e X-Total-Count", async () => {
  const s = await iniciar();
  try {
    await s.req("POST", "/livros", { titulo: "Úrsula", autor: "Maria Firmina", ano: 1859 });
    await s.req("POST", "/livros", { titulo: "iracema", autor: "José de ALENCAR", ano: 1865 });
    await s.req("POST", "/livros", { titulo: "Senhora", autor: "José de Alencar" });
    await s.req("POST", "/livros", { titulo: "Ubirajara", autor: "José de Alencar", ano: 1874 });
    await s.req("POST", "/livros", { titulo: "Diva", autor: "Jose de Alencar", ano: 1874 });
    await s.req("POST", "/livros/4/emprestimo", { leitor: "Ana" });
    const ids = (r: Resposta) => r.json.map((l: { id: number }) => l.id);
    const a = await s.req("GET", "/livros?autor=JOSÉ%20DE%20alencar");
    assert.deepEqual(ids(a), [2, 3, 4, 5]);
    assert.equal(a.headers.get("x-total-count"), "4");
    assert.deepEqual(ids(await s.req("GET", "/livros?ordem=titulo")), [5, 2, 3, 4, 1]);
    assert.deepEqual(ids(await s.req("GET", "/livros?ordem=-ano")), [4, 5, 2, 1, 3]);
    const p = await s.req("GET", "/livros?autor=alencar&disponivel=true&ordem=-ano&limite=2&pagina=2");
    assert.deepEqual(ids(p), [3]);
    assert.equal(p.headers.get("x-total-count"), "3");
    assert.deepEqual((await s.req("GET", "/livros?limite=2&pagina=9")).json, []);
    for (const q of ["ordem=autor", "ordem=ano", "disponivel=sim", "limite=0", "limite=101", "limite=2&pagina=0", "limite=1.5"]) {
      assert.equal((await s.req("GET", `/livros?${q}`)).status, 400, q);
    }
  } finally { await s.fechar(); }
});

test("rotas inexistentes, ids inválidos e 405", async () => {
  const s = await iniciar();
  try {
    await s.req("POST", "/livros", CORTICO);
    for (const c of ["/livros/0", "/livros/1abc", "/livros/-1", "/livros/2", "/autores", "/livros/1/reserva", "/livros/1/emprestimo/x"]) {
      const r = await s.req("GET", c);
      assert.equal(r.status, 404, c);
      assert.equal(typeof r.json.erro, "string");
    }
    assert.equal((await s.req("PUT", "/livros/1", CORTICO)).status, 405);
    assert.equal((await s.req("DELETE", "/livros")).status, 405);
    assert.equal((await s.req("GET", "/livros/1/emprestimo")).status, 405);
  } finally { await s.fechar(); }
});

test("servidores sem arquivo têm acervos independentes", async () => {
  const s1 = await iniciar();
  const s2 = await iniciar();
  try {
    await s1.req("POST", "/livros", CORTICO);
    assert.deepEqual((await s2.req("GET", "/livros")).json, []);
    assert.equal((await s2.req("POST", "/livros", CORTICO)).json.id, 1);
  } finally { await s1.fechar(); await s2.fechar(); }
});

test("persistência: estado salvo antes da resposta", async () => {
  const { dir, limpar } = pastaTemporaria();
  const arquivo = join(dir, "acervo.json");
  try {
    const s = await iniciar({ arquivo });
    try {
      await s.req("POST", "/livros", CORTICO);
      assert.deepEqual(lerArquivo(arquivo), {
        proximoId: 2,
        livros: [{ id: 1, titulo: "O Cortiço", autor: "Aluísio Azevedo", ano: 1890, leitor: null, versao: 1 }],
      });
      await s.req("POST", "/livros/1/emprestimo", { leitor: "Ana" });
      assert.deepEqual(lerArquivo(arquivo).livros[0], { id: 1, titulo: "O Cortiço", autor: "Aluísio Azevedo", ano: 1890, leitor: "Ana", versao: 2 });
      await s.req("DELETE", "/livros/1/emprestimo");
      await s.req("DELETE", "/livros/1");
      assert.deepEqual(lerArquivo(arquivo), { proximoId: 2, livros: [] });
    } finally { await s.fechar(); }
  } finally { limpar(); }
});

test("persistência: reinício preserva livros, versões, empréstimos e proximoId", async () => {
  const { dir, limpar } = pastaTemporaria();
  const arquivo = join(dir, "acervo.json");
  try {
    const s1 = await iniciar({ arquivo });
    for (const t of ["A", "B", "C"]) await s1.req("POST", "/livros", { titulo: t, autor: "X" });
    await s1.req("PATCH", "/livros/2", { ano: 2001 });
    await s1.req("POST", "/livros/1/emprestimo", { leitor: "Ana" });
    await s1.req("POST", "/livros/2/emprestimo", { leitor: "ana" });
    await s1.req("DELETE", "/livros/3");
    await s1.fechar();

    const s2 = await iniciar({ arquivo });
    try {
      const b = await s2.req("GET", "/livros/2");
      assert.equal(b.headers.get("etag"), '"3"');
      assert.deepEqual(b.json, { id: 2, titulo: "B", autor: "X", ano: 2001, disponivel: false, leitor: "ana" });
      assert.equal((await s2.req("GET", "/livros/3")).status, 404);
      assert.equal((await s2.req("POST", "/livros", { titulo: "C", autor: "X" })).json.id, 4);
      assert.equal((await s2.req("POST", "/livros/4/emprestimo", { leitor: "ANA" })).status, 409);
      assert.equal((await s2.req("PATCH", "/livros/1", { ano: 1 }, { "If-Match": '"2"' })).status, 200);
      assert.equal((await s2.req("GET", "/livros?disponivel=false")).headers.get("x-total-count"), "2");
    } finally { await s2.fechar(); }
  } finally { limpar(); }
});

test("persistência: erros não alteram o arquivo; arquivo inexistente e inválido", async () => {
  const { dir, limpar } = pastaTemporaria();
  const arquivo = join(dir, "acervo.json");
  try {
    const s = await iniciar({ arquivo });
    try {
      assert.deepEqual((await s.req("GET", "/livros")).json, []);
      await s.req("POST", "/livros", CORTICO);
      const antes = readFileSync(arquivo, "utf8");
      await s.req("POST", "/livros", CORTICO);                                   // 409
      await s.req("PATCH", "/livros/1", { ano: 2000 }, { "If-Match": '"9"' });   // 412
      await s.req("POST", "/livros/1/emprestimo", {});                           // 400
      await s.req("DELETE", "/livros/1/emprestimo");                             // 409
      await s.req("POST", "/livros", { titulo: "", autor: "X" });                // 400
      assert.equal(readFileSync(arquivo, "utf8"), antes);
    } finally { await s.fechar(); }

    writeFileSync(arquivo, "{ quebrado", "utf8");
    await assert.rejects(criarServidor({ arquivo }));
    writeFileSync(arquivo, JSON.stringify({ livros: [] }), "utf8");
    await assert.rejects(criarServidor({ arquivo }));
  } finally { limpar(); }
});

test("persistência: requisições simultâneas", async () => {
  const { dir, limpar } = pastaTemporaria();
  const arquivo = join(dir, "acervo.json");
  try {
    const s1 = await iniciar({ arquivo });
    const respostas = await Promise.all(
      Array.from({ length: 30 }, (_, i) => s1.req("POST", "/livros", { titulo: `Livro ${i}`, autor: "Autor" })));
    assert.deepEqual(respostas.map((r) => r.json.id).sort((a: number, b: number) => a - b), Array.from({ length: 30 }, (_, i) => i + 1));
    await Promise.all([3, 6, 9].map((id) => s1.req("POST", `/livros/${id}/emprestimo`, { leitor: "Leitor" })));
    await s1.fechar();
    const estado = lerArquivo(arquivo);
    assert.equal(estado.proximoId, 31);
    assert.equal(estado.livros.length, 30);
    assert.equal(estado.livros.filter((l: { leitor: string | null }) => l.leitor !== null).length, 2);
    const s2 = await iniciar({ arquivo });
    try {
      assert.equal((await s2.req("GET", "/livros?disponivel=true")).headers.get("x-total-count"), "28");
    } finally { await s2.fechar(); }
  } finally { limpar(); }
});
