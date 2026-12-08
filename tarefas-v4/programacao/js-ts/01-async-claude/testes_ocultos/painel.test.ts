import { test } from "node:test";
import assert from "node:assert/strict";
import { montarPainel, textoDe } from "../painel.ts";
import type { Resultado } from "../previsoes.ts";

test("textoDe: arredonda para cima e traduz erros", () => {
  const ok = (minutos: number): Resultado => ({ parada: "A", ok: true, minutos });
  assert.deepEqual([0, 0.2, 1, 6.01, 12].map((m) => textoDe(ok(m))), ["agora", "1 min", "1 min", "7 min", "12 min"]);
  const erros = ["timeout", "falha", "inexistente", "cancelada"] as const;
  assert.deepEqual(erros.map((erro) => textoDe({ parada: "A", ok: false, erro })),
    ["sem resposta", "indisponível", "parada inexistente", "cancelada"]);
});

test("montarPainel: ordem, empates, erros no fim e resumo", () => {
  const p = montarPainel([
    { parada: " B ", ok: false, erro: "falha" },
    { parada: "C", ok: true, minutos: 4.5 },
    { parada: "A", ok: true, minutos: 2 },
    { parada: "D", ok: true, minutos: 5 },
    { parada: "", ok: false, erro: "inexistente" },
    { parada: "E", ok: true, minutos: 0 },
  ]);
  assert.deepEqual(p, {
    itens: [
      { parada: "E", texto: "agora", minutos: 0 },
      { parada: "A", texto: "2 min", minutos: 2 },
      { parada: "C", texto: "5 min", minutos: 5 },
      { parada: "D", texto: "5 min", minutos: 5 },
      { parada: "B", texto: "indisponível", minutos: null },
      { parada: "", texto: "parada inexistente", minutos: null },
    ],
    disponiveis: 4,
    proxima: "E",
  });
  assert.deepEqual(montarPainel([{ parada: "X", ok: false, erro: "timeout" }]),
    { itens: [{ parada: "X", texto: "sem resposta", minutos: null }], disponiveis: 0, proxima: null });
  assert.deepEqual(montarPainel([]), { itens: [], disponiveis: 0, proxima: null });
});
