import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { criarArmazem } from "../armazem.ts";

function pastaTemporaria(): { dir: string; limpar: () => void } {
  const dir = mkdtempSync(join(import.meta.dirname, "tmp-"));
  return { dir, limpar: () => rmSync(dir, { recursive: true, force: true }) };
}

test("armazém: arquivo inexistente devolve null e ida-e-volta preserva Estado", async () => {
  const { dir, limpar } = pastaTemporaria();
  try {
    const arquivo = join(dir, "estado.json");
    const armazem = criarArmazem(arquivo);
    assert.equal(await armazem.carregar(), null);
    const estado = {
      proximoId: 5,
      livros: [{ id: 2, titulo: "Iracema", autor: "José de Alencar", ano: 1865, leitor: "Ana", versao: 3 }],
    };
    await armazem.salvar(estado);
    assert.deepEqual(await criarArmazem(arquivo).carregar(), estado);
  } finally { limpar(); }
});

test("armazém: gravações simultâneas são aplicadas na ordem das chamadas", async () => {
  const { dir, limpar } = pastaTemporaria();
  try {
    const arquivo = join(dir, "fila.json");
    const armazem = criarArmazem(arquivo);
    const estados = Array.from({ length: 40 }, (_, i) => ({
      proximoId: i + 2,
      livros: [{ id: 1, titulo: "T".repeat(5000 - i * 100), autor: "A", ano: i, leitor: null, versao: i + 1 }],
    }));
    await Promise.all(estados.map((e) => armazem.salvar(e)));
    assert.deepEqual(await armazem.carregar(), estados[39]);
    assert.deepEqual(await criarArmazem(arquivo).carregar(), estados[39]);
  } finally { limpar(); }
});

test("armazém: rejeita JSON inválido ou estrutura sem proximoId numérico e livros lista", async () => {
  const { dir, limpar } = pastaTemporaria();
  try {
    const arquivo = join(dir, "invalido.json");
    const armazem = criarArmazem(arquivo);
    for (const conteudo of ["[1, 2", JSON.stringify({ proximoId: "1", livros: [] }), JSON.stringify({ proximoId: 1, livros: {} }), JSON.stringify(null)]) {
      writeFileSync(arquivo, conteudo, "utf8");
      await assert.rejects(armazem.carregar(), conteudo);
    }
  } finally { limpar(); }
});
