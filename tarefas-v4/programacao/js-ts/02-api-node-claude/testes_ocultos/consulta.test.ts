import { test } from "node:test";
import assert from "node:assert/strict";
import { consultar } from "../consulta.ts";
import { ErroAcervo } from "../acervo.ts";
import type { Livro } from "../acervo.ts";

const livro = (id: number, titulo: string, autor: string, ano: number | null, leitor: string | null = null): Livro =>
  ({ id, titulo, autor, ano, disponivel: leitor === null, leitor });

const statusDe = (fn: () => unknown) => {
  try { fn(); } catch (e) { assert.ok(e instanceof ErroAcervo, String(e)); return e.status; }
  return 0;
};

test("consulta: pura e ordena por id, titulo normalizado e -ano", () => {
  const livros = [livro(3, "Éden", "Ana", null), livro(1, "eva", "Ána Paula", 1990, "x"), livro(2, "Abc", "Bia", 1990)];
  const original = JSON.stringify(livros);
  assert.deepEqual(consultar(livros, new URLSearchParams("")).itens.map((l) => l.id), [1, 2, 3]);
  assert.deepEqual(consultar(livros, new URLSearchParams("ordem=titulo")).itens.map((l) => l.id), [2, 3, 1]);
  assert.deepEqual(consultar(livros, new URLSearchParams("ordem=-ano")).itens.map((l) => l.id), [1, 2, 3]);
  const empate = [livro(4, "Eden", "A", null), livro(2, "eden", "B", null)];
  assert.deepEqual(consultar(empate, new URLSearchParams("ordem=titulo")).itens.map((l) => l.id), [2, 4]);
  assert.equal(JSON.stringify(livros), original);
});

test("consulta: filtros combinados, total pré-paginação e pagina sem limite", () => {
  const livros = [
    livro(1, "Úrsula", "Maria Firmina", 1859),
    livro(2, "iracema", "José de ALENCAR", 1865),
    livro(3, "Senhora", "José de Alencar", null),
    livro(4, "Ubirajara", "José de Alencar", 1874, "Ana"),
    livro(5, "Diva", "Jose de Alencar", 1874),
  ];
  const r = consultar(livros, new URLSearchParams("autor=JOSÉ%20DE%20alencar&disponivel=true&ordem=-ano&limite=2&pagina=2"));
  assert.deepEqual([r.total, r.itens.map((l) => l.id)], [3, [3]]);
  const semLimite = consultar(livros, new URLSearchParams("disponivel=false&pagina=9"));
  assert.deepEqual([semLimite.total, semLimite.itens.map((l) => l.id)], [1, [4]]);
  const vazia = consultar(livros, new URLSearchParams("limite=2&pagina=10"));
  assert.deepEqual([vazia.total, vazia.itens], [5, []]);
});

test("consulta: rejeita parâmetros inválidos com ErroAcervo 400", () => {
  const livros = [livro(1, "A", "B", 2000)];
  for (const q of ["ordem=x", "ordem=ano", "disponivel=1", "disponivel=sim", "limite=0", "limite=101", "limite=abc", "limite=2&pagina=0", "limite=2&pagina=-1"]) {
    assert.equal(statusDe(() => consultar(livros, new URLSearchParams(q))), 400, q);
  }
});
