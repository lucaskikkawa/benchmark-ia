import { test } from "node:test";
import assert from "node:assert/strict";
import { CachePrevisoes } from "../cache.ts";

test("cache: validade, desconto de minutos e chave com trim", () => {
  let agora = 1_000_000;
  const c = new CachePrevisoes(180_000, () => agora);
  c.guardar(" A ", 5);
  assert.equal(c.obter("A"), 5);
  agora += 59_999;
  assert.equal(c.obter("A "), 5);
  agora += 1;
  assert.equal(c.obter("A"), 4);
  agora += 120_000 - 1;
  assert.equal(c.obter("A"), 3);
  agora += 1;
  assert.equal(c.obter("A"), undefined);
  assert.equal(c.tamanho, 0);
  c.guardar("B", 1);
  agora += 150_000;
  assert.equal(c.obter("B"), 0);
  assert.equal(c.obter("Z"), undefined);
});

test("cache: validade zero e inválida", () => {
  const c = new CachePrevisoes(0, () => 5);
  c.guardar("A", 3);
  assert.equal(c.obter("A"), undefined);
  for (const v of [-1, NaN, Infinity]) assert.throws(() => new CachePrevisoes(v, () => 0), RangeError);
});
