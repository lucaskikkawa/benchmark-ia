import { test } from "node:test";
import assert from "node:assert/strict";
import { consultarPrevisoes } from "../previsoes.ts";
import { RelogioFalso } from "./relogio_falso.ts";

type Passo = { demora: number; valor?: number; erro?: boolean };

// buscar falso: cada chamada de uma parada consome o próximo passo do roteiro.
function criarBuscar(relogio: RelogioFalso, roteiro: Record<string, Passo[]>) {
  const chamadas: { parada: string; inicio: number; sinal: AbortSignal }[] = [];
  let ativos = 0;
  let maxAtivos = 0;
  const usados: Record<string, number> = {};
  const buscar = async (parada: string, sinal: AbortSignal): Promise<number> => {
    chamadas.push({ parada, inicio: relogio.agora, sinal });
    const n = usados[parada] ?? 0;
    usados[parada] = n + 1;
    const lista = roteiro[parada] ?? [{ demora: 10, valor: 1 }];
    const passo = lista[Math.min(n, lista.length - 1)];
    ativos++;
    maxAtivos = Math.max(maxAtivos, ativos);
    try {
      await relogio.dormir(passo.demora);
    } finally {
      ativos--;
    }
    if (passo.erro) throw new Error("serviço indisponível");
    return passo.valor ?? 0;
  };
  return { buscar, chamadas, maxAtivos: () => maxAtivos };
}

const base = { concorrencia: 2, tentativas: 3, timeoutMs: 100, esperaBaseMs: 50 };

test("sucesso simples preserva a ordem", async () => {
  const r = new RelogioFalso();
  const b = criarBuscar(r, { A: [{ demora: 30, valor: 5 }], B: [{ demora: 10, valor: 7 }], C: [{ demora: 20, valor: 0 }] });
  const res = await r.executar(consultarPrevisoes(["A", "B", "C"], b.buscar, { ...base, relogio: r }));
  assert.deepEqual(res, [
    { parada: "A", ok: true, minutos: 5 },
    { parada: "B", ok: true, minutos: 7 },
    { parada: "C", ok: true, minutos: 0 },
  ]);
});

test("lista vazia", async () => {
  const r = new RelogioFalso();
  const b = criarBuscar(r, {});
  assert.deepEqual(await r.executar(consultarPrevisoes([], b.buscar, { ...base, relogio: r })), []);
  assert.equal(b.chamadas.length, 0);
});

test("respeita e aproveita a concorrência", async () => {
  const r = new RelogioFalso();
  const roteiro: Record<string, Passo[]> = {};
  const paradas = ["p1", "p2", "p3", "p4", "p5", "p6", "p7"];
  for (const p of paradas) roteiro[p] = [{ demora: 40, valor: 1 }];
  const b = criarBuscar(r, roteiro);
  const res = await r.executar(consultarPrevisoes(paradas, b.buscar, { ...base, concorrencia: 3, relogio: r }));
  assert.equal(res.length, 7);
  assert.equal(b.maxAtivos(), 3);
  assert.deepEqual(b.chamadas.map((c) => c.inicio), [0, 0, 0, 40, 40, 40, 80]);
});

test("próxima parada começa assim que uma termina", async () => {
  const r = new RelogioFalso();
  const b = criarBuscar(r, { A: [{ demora: 90, valor: 1 }], B: [{ demora: 10, valor: 1 }], C: [{ demora: 10, valor: 1 }], D: [{ demora: 10, valor: 1 }] });
  await r.executar(consultarPrevisoes(["A", "B", "C", "D"], b.buscar, { ...base, relogio: r }));
  assert.deepEqual(b.chamadas.map((c) => [c.parada, c.inicio]), [["A", 0], ["B", 0], ["C", 10], ["D", 20]]);
});

test("retry com backoff exponencial até ter sucesso", async () => {
  const r = new RelogioFalso();
  const b = criarBuscar(r, { A: [{ demora: 5, erro: true }, { demora: 5, erro: true }, { demora: 5, valor: 9 }] });
  const res = await r.executar(consultarPrevisoes(["A"], b.buscar, { ...base, relogio: r }));
  assert.deepEqual(res, [{ parada: "A", ok: true, minutos: 9 }]);
  // tentativa 1 em 0 (falha em 5), espera 50 -> tentativa 2 em 55 (falha em 60), espera 100 -> tentativa 3 em 160
  assert.deepEqual(b.chamadas.map((c) => c.inicio), [0, 55, 160]);
});

test("todas falham: erro 'falha' e sem espera após a última", async () => {
  const r = new RelogioFalso();
  const b = criarBuscar(r, { A: [{ demora: 0, erro: true }] });
  const res = await r.executar(consultarPrevisoes(["A", "B"], b.buscar, { ...base, concorrencia: 1, tentativas: 2, relogio: r }));
  assert.deepEqual(res[0], { parada: "A", ok: false, erro: "falha" });
  // A: tentativa em 0, espera 50, tentativa em 50 (falha em 50); B começa logo em 50
  assert.deepEqual(b.chamadas.map((c) => [c.parada, c.inicio]), [["A", 0], ["A", 50], ["B", 50]]);
});

test("timeout aborta o sinal e é tentado de novo", async () => {
  const r = new RelogioFalso();
  const b = criarBuscar(r, { A: [{ demora: 500, valor: 1 }, { demora: 20, valor: 3 }] });
  const res = await r.executar(consultarPrevisoes(["A"], b.buscar, { ...base, relogio: r }));
  assert.deepEqual(res, [{ parada: "A", ok: true, minutos: 3 }]);
  assert.equal(b.chamadas[0].sinal.aborted, true);
  assert.equal(b.chamadas[1].sinal.aborted, false);
  assert.notEqual(b.chamadas[0].sinal, b.chamadas[1].sinal);
  assert.deepEqual(b.chamadas.map((c) => c.inicio), [0, 150]);
});

test("erro final depende da última tentativa", async () => {
  const r = new RelogioFalso();
  const b = criarBuscar(r, {
    X: [{ demora: 5, erro: true }, { demora: 999, valor: 1 }],
    Y: [{ demora: 999, valor: 1 }, { demora: 5, erro: true }],
  });
  const res = await r.executar(consultarPrevisoes(["X", "Y"], b.buscar, { ...base, tentativas: 2, relogio: r }));
  assert.deepEqual(res, [
    { parada: "X", ok: false, erro: "timeout" },
    { parada: "Y", ok: false, erro: "falha" },
  ]);
});

test("erro tardio depois do timeout não vira rejeição não tratada", async () => {
  const r = new RelogioFalso();
  const naoTratadas: unknown[] = [];
  const ouvinte = (e: unknown) => { naoTratadas.push(e); };
  process.on("unhandledRejection", ouvinte);
  try {
    const b = criarBuscar(r, { A: [{ demora: 150, erro: true }, { demora: 150, erro: true }] });
    const res = await r.executar(consultarPrevisoes(["A"], b.buscar, { ...base, tentativas: 2, relogio: r }));
    assert.deepEqual(res, [{ parada: "A", ok: false, erro: "timeout" }]);
    await r.esvaziar();
    await new Promise((ok) => setTimeout(ok, 20));
    assert.deepEqual(naoTratadas, []);
  } finally {
    process.off("unhandledRejection", ouvinte);
  }
});

test("exceção síncrona em buscar conta como falha", async () => {
  const r = new RelogioFalso();
  let n = 0;
  const buscar = (_p: string, _s: AbortSignal): Promise<number> => {
    n++;
    if (n === 1) throw new Error("síncrono");
    return Promise.resolve(4);
  };
  const res = await r.executar(consultarPrevisoes(["A"], buscar, { ...base, relogio: r }));
  assert.deepEqual(res, [{ parada: "A", ok: true, minutos: 4 }]);
  assert.equal(n, 2);
});

test("parâmetros inválidos rejeitam com RangeError sem chamar buscar", async () => {
  const r = new RelogioFalso();
  const b = criarBuscar(r, {});
  for (const extra of [{ concorrencia: 0 }, { tentativas: 0 }, { concorrencia: 1.5 }, { tentativas: -1 }]) {
    await assert.rejects(consultarPrevisoes(["A"], b.buscar, { ...base, ...extra, relogio: r }), RangeError);
  }
  assert.equal(b.chamadas.length, 0);
});

test("paradas repetidas são consultadas de novo", async () => {
  const r = new RelogioFalso();
  const b = criarBuscar(r, { A: [{ demora: 10, valor: 1 }, { demora: 10, valor: 2 }] });
  const res = await r.executar(consultarPrevisoes(["A", "A"], b.buscar, { ...base, concorrencia: 1, relogio: r }));
  assert.deepEqual(res.map((x) => (x.ok ? x.minutos : null)), [1, 2]);
});
