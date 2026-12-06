import { test } from "node:test";
import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { criarServidor } from "../servidor.ts";

async function iniciar() {
  const servidor = criarServidor();
  await new Promise<void>((ok) => servidor.listen(0, "127.0.0.1", ok));
  const { port } = servidor.address() as AddressInfo;
  const base = `http://127.0.0.1:${port}`;
  const req = async (metodo: string, caminho: string, corpo?: unknown, bruto?: string) => {
    const r = await fetch(base + caminho, {
      method: metodo,
      headers: corpo !== undefined || bruto !== undefined ? { "content-type": "application/json" } : {},
      body: bruto ?? (corpo !== undefined ? JSON.stringify(corpo) : undefined),
    });
    const texto = await r.text();
    return { status: r.status, headers: r.headers, texto, json: texto ? JSON.parse(texto) : undefined };
  };
  const fechar = () => new Promise<void>((ok) => { servidor.closeAllConnections(); servidor.close(() => ok()); });
  return { req, fechar };
}

const CORTICO = { titulo: "O Cortiço", autor: "Aluísio Azevedo", ano: 1890 };

test("criar e obter livro", async () => {
  const s = await iniciar();
  try {
    const r = await s.req("POST", "/livros", { titulo: "  O Cortiço ", autor: " Aluísio Azevedo", ano: 1890 });
    assert.equal(r.status, 201);
    assert.equal(r.headers.get("location"), "/livros/1");
    assert.match(r.headers.get("content-type") ?? "", /^application\/json/);
    assert.deepEqual(r.json, { id: 1, titulo: "O Cortiço", autor: "Aluísio Azevedo", ano: 1890, disponivel: true, leitor: null });
    const g = await s.req("GET", "/livros/1");
    assert.equal(g.status, 200);
    assert.deepEqual(g.json, r.json);
  } finally { await s.fechar(); }
});

test("ano opcional e listagem ordenada", async () => {
  const s = await iniciar();
  try {
    await s.req("POST", "/livros", { titulo: "B", autor: "X" });
    await s.req("POST", "/livros", { titulo: "A", autor: "Y", ano: null });
    const r = await s.req("GET", "/livros");
    assert.equal(r.status, 200);
    assert.deepEqual(r.json.map((l: { id: number; ano: unknown }) => [l.id, l.ano]), [[1, null], [2, null]]);
    const vazio = await (await iniciar());
    try { assert.deepEqual((await vazio.req("GET", "/livros")).json, []); } finally { await vazio.fechar(); }
  } finally { await s.fechar(); }
});

test("validação do POST /livros", async () => {
  const s = await iniciar();
  try {
    const invalidos: unknown[] = [{ autor: "X" }, { titulo: "  ", autor: "X" }, { titulo: "T", autor: 5 },
      { titulo: "T", autor: "X", ano: "1890" }, { titulo: "T", autor: "X", ano: 18.5 }, [CORTICO], "texto", null];
    for (const corpo of invalidos) {
      const r = await s.req("POST", "/livros", corpo);
      assert.equal(r.status, 400, JSON.stringify(corpo));
      assert.equal(typeof r.json.erro, "string");
    }
    assert.equal((await s.req("POST", "/livros", undefined, "{nao é json")).status, 400);
    assert.deepEqual((await s.req("GET", "/livros")).json, []);
  } finally { await s.fechar(); }
});

test("filtros de listagem", async () => {
  const s = await iniciar();
  try {
    await s.req("POST", "/livros", { titulo: "Iracema", autor: "José de Alencar" });
    await s.req("POST", "/livros", { titulo: "O Guarani", autor: "JOSÉ DE ALENCAR" });
    await s.req("POST", "/livros", CORTICO);
    await s.req("POST", "/livros/2/emprestimo", { leitor: "Ana" });
    const ids = async (q: string) => (await s.req("GET", "/livros" + q)).json.map((l: { id: number }) => l.id);
    assert.deepEqual(await ids("?autor=alencar"), [1, 2]);
    assert.deepEqual(await ids("?disponivel=true"), [1, 3]);
    assert.deepEqual(await ids("?disponivel=false"), [2]);
    assert.deepEqual(await ids("?autor=" + encodeURIComponent("josé") + "&disponivel=true"), [1]);
    assert.deepEqual(await ids("?autor=machado"), []);
  } finally { await s.fechar(); }
});

test("emprestar e devolver", async () => {
  const s = await iniciar();
  try {
    await s.req("POST", "/livros", CORTICO);
    const e = await s.req("POST", "/livros/1/emprestimo", { leitor: "  Ana " });
    assert.equal(e.status, 200);
    assert.deepEqual(e.json, { id: 1, ...CORTICO, disponivel: false, leitor: "Ana" });
    assert.equal((await s.req("POST", "/livros/1/emprestimo", { leitor: "Bia" })).status, 409);
    const d = await s.req("DELETE", "/livros/1/emprestimo");
    assert.equal(d.status, 200);
    assert.equal(d.json.disponivel, true);
    assert.equal(d.json.leitor, null);
    assert.equal((await s.req("DELETE", "/livros/1/emprestimo")).status, 409);
  } finally { await s.fechar(); }
});

test("leitor inválido no empréstimo", async () => {
  const s = await iniciar();
  try {
    await s.req("POST", "/livros", CORTICO);
    for (const corpo of [{}, { leitor: "" }, { leitor: "   " }, { leitor: 3 }]) {
      assert.equal((await s.req("POST", "/livros/1/emprestimo", corpo)).status, 400);
    }
    assert.equal((await s.req("POST", "/livros/1/emprestimo", undefined, "???")).status, 400);
    assert.equal((await s.req("GET", "/livros/1")).json.disponivel, true);
  } finally { await s.fechar(); }
});

test("remover livro", async () => {
  const s = await iniciar();
  try {
    await s.req("POST", "/livros", CORTICO);
    await s.req("POST", "/livros", { titulo: "Dom Casmurro", autor: "Machado de Assis" });
    await s.req("POST", "/livros/2/emprestimo", { leitor: "Ana" });
    assert.equal((await s.req("DELETE", "/livros/2")).status, 409);
    const r = await s.req("DELETE", "/livros/1");
    assert.equal(r.status, 204);
    assert.equal(r.texto, "");
    assert.equal((await s.req("GET", "/livros/1")).status, 404);
    assert.equal((await s.req("DELETE", "/livros/1")).status, 404);
    const novo = await s.req("POST", "/livros", { titulo: "Novo", autor: "Z" });
    assert.equal(novo.json.id, 3);
  } finally { await s.fechar(); }
});

test("ids inválidos e inexistentes dão 404", async () => {
  const s = await iniciar();
  try {
    await s.req("POST", "/livros", CORTICO);
    for (const id of ["0", "-1", "abc", "1.0", "1abc", "99"]) {
      const r = await s.req("GET", `/livros/${id}`);
      assert.equal(r.status, 404, id);
      assert.equal(typeof r.json.erro, "string");
    }
    assert.equal((await s.req("POST", "/livros/99/emprestimo", { leitor: "Ana" })).status, 404);
    assert.equal((await s.req("DELETE", "/livros/99/emprestimo")).status, 404);
  } finally { await s.fechar(); }
});

test("rotas desconhecidas e métodos não suportados", async () => {
  const s = await iniciar();
  try {
    await s.req("POST", "/livros", CORTICO);
    assert.equal((await s.req("GET", "/")).status, 404);
    assert.equal((await s.req("GET", "/autores")).status, 404);
    assert.equal((await s.req("GET", "/livros/1/capa")).status, 404);
    assert.equal((await s.req("PUT", "/livros")).status, 405);
    assert.equal((await s.req("PATCH", "/livros/1", { titulo: "x" })).status, 405);
    assert.equal((await s.req("GET", "/livros/1/emprestimo")).status, 405);
  } finally { await s.fechar(); }
});

test("servidores independentes", async () => {
  const a = await iniciar();
  const b = await iniciar();
  try {
    await a.req("POST", "/livros", CORTICO);
    assert.deepEqual((await b.req("GET", "/livros")).json, []);
    assert.equal((await b.req("POST", "/livros", CORTICO)).json.id, 1);
  } finally { await a.fechar(); await b.fechar(); }
});
