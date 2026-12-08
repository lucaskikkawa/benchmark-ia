import { test } from "node:test";
import assert from "node:assert/strict";
import { criarAcervo, ErroAcervo } from "../acervo.ts";

const statusDe = (fn: () => unknown) => {
  try { fn(); } catch (e) { assert.ok(e instanceof ErroAcervo, String(e)); return e.status; }
  return 0;
};

test("acervo: criar, versão, emprestar/atualizar e exportar cópia", () => {
  const a = criarAcervo();
  const l = a.criar({ titulo: " Dom Casmurro ", autor: "Machado" });
  assert.deepEqual(l, { id: 1, titulo: "Dom Casmurro", autor: "Machado", ano: null, disponivel: true, leitor: null });
  assert.equal(a.versao(1), 1);
  a.emprestar(1, { leitor: " Bia " });
  assert.equal(a.obter(1).leitor, "Bia");
  a.atualizar(1, { ano: 1899 }, '"2"');
  assert.equal(a.versao(1), 3);
  assert.equal(statusDe(() => a.criar({ titulo: "dom casmurro", autor: "MACHADO" })), 409);
  assert.equal(statusDe(() => a.atualizar(1, { ano: 1 }, '"2"')), 412);
  assert.equal(statusDe(() => a.remover(1)), 409);
  assert.equal(statusDe(() => a.obter(2)), 404);
  assert.equal(statusDe(() => a.versao(2)), 404);
  assert.equal(statusDe(() => a.devolver(7)), 404);
  assert.equal(statusDe(() => a.emprestar(1, "Bia")), 400);
  assert.deepEqual(a.exportar(), { proximoId: 2, livros: [{ id: 1, titulo: "Dom Casmurro", autor: "Machado", ano: 1899, leitor: "Bia", versao: 3 }] });
  const copia = a.exportar();
  copia.livros[0].titulo = "mudado";
  assert.equal(a.obter(1).titulo, "Dom Casmurro");
});

test("acervo: a partir de Estado, ordem por id e limite por leitor", () => {
  const a = criarAcervo({ proximoId: 10, livros: [
    { id: 7, titulo: "Z", autor: "Y", ano: null, leitor: null, versao: 4 },
    { id: 3, titulo: "Q", autor: "Y", ano: 2000, leitor: "Rui", versao: 2 },
  ] });
  assert.deepEqual(a.listar().map((l) => [l.id, l.disponivel]), [[3, false], [7, true]]);
  assert.equal(a.versao(7), 4);
  assert.equal(a.criar({ titulo: "N", autor: "Y" }).id, 10);
  a.emprestar(7, { leitor: "rui" });
  assert.equal(statusDe(() => a.emprestar(10, { leitor: "RUI" })), 409);
  a.devolver(3);
  assert.equal(a.emprestar(10, { leitor: "RUI" }).disponivel, false);
  assert.equal(a.exportar().proximoId, 11);
});

test("acervo: precedência de erros em atualizar, remover, emprestar e devolver", () => {
  const a = criarAcervo();
  a.criar({ titulo: "A", autor: "X", ano: 1900 });
  a.criar({ titulo: "B", autor: "X", ano: 2000 });
  // atualizar: 404 -> 412 -> 400 -> 409
  assert.equal(statusDe(() => a.atualizar(9, { extra: 1 }, '"9"')), 404);
  assert.equal(statusDe(() => a.atualizar(1, { extra: 1 }, '"9"')), 412);
  assert.equal(statusDe(() => a.atualizar(1, { extra: 1 }, '"1"')), 400);
  assert.equal(statusDe(() => a.atualizar(1, { titulo: "b" }, '"1"')), 409);
  assert.equal(a.atualizar(1, { titulo: " a " }, '"1"').titulo, "a");
  // remover: 404 -> 412 -> 409
  a.emprestar(1, { leitor: "Ana" }); // versao 3
  assert.equal(statusDe(() => a.remover(9, '"1"')), 404);
  assert.equal(statusDe(() => a.remover(1, '"2"')), 412);
  assert.equal(statusDe(() => a.remover(1, '"3"')), 409);
  // emprestar: 404 -> 400 -> 409; devolver: 404 -> 409
  assert.equal(statusDe(() => a.emprestar(9, {})), 404);
  assert.equal(statusDe(() => a.emprestar(1, { leitor: "  " })), 400);
  assert.equal(statusDe(() => a.emprestar(1, { leitor: "Bia" })), 409);
  assert.equal(statusDe(() => a.devolver(2)), 409);
});

test("acervo: remoção não reutiliza id e validação de campos", () => {
  const a = criarAcervo();
  a.criar({ titulo: "T1", autor: "A1", ano: null });
  a.remover(1, '"1"');
  assert.equal(a.criar({ titulo: "T1", autor: "A1" }).id, 2);
  for (const ruim of [null, [], { titulo: "", autor: "A" }, { titulo: "T", autor: " " }, { titulo: "T", autor: "A", ano: 1.5 }]) {
    assert.equal(statusDe(() => a.criar(ruim)), 400);
  }
  assert.equal(statusDe(() => a.atualizar(2, {})), 400);
  assert.equal(statusDe(() => a.atualizar(2, { titulo: "X", outro: 1 })), 400);
});
