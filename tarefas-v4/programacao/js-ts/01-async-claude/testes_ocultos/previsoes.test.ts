import { test } from "node:test";
import assert from "node:assert/strict";
import { consultarPrevisoes } from "../previsoes.ts";
import type { Resultado } from "../previsoes.ts";
import { RelogioFalso } from "./relogio_falso.ts";

type Passo = { demora: number; valor?: unknown; erro?: boolean; inexistente?: boolean };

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
    if (passo.inexistente) {
      const e = new Error("parada não existe");
      e.name = "NaoEncontrado";
      throw e;
    }
    if (passo.erro) throw new Error("serviço indisponível");
    return (passo.valor ?? 0) as number;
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

test("retry com backoff exponencial até ter sucesso", async () => {
  const r = new RelogioFalso();
  const b = criarBuscar(r, { A: [{ demora: 5, erro: true }, { demora: 5, erro: true }, { demora: 5, valor: 9 }] });
  const res = await r.executar(consultarPrevisoes(["A"], b.buscar, { ...base, relogio: r }));
  assert.deepEqual(res, [{ parada: "A", ok: true, minutos: 9 }]);
  // tentativa 1 em 0 (falha em 5), espera 50 -> tentativa 2 em 55 (falha em 60), espera 100 -> tentativa 3 em 160
  assert.deepEqual(b.chamadas.map((c) => c.inicio), [0, 55, 160]);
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

test("parâmetros inválidos rejeitam com RangeError sem chamar buscar", async () => {
  const r = new RelogioFalso();
  const b = criarBuscar(r, {});
  for (const extra of [{ concorrencia: 0 }, { tentativas: 0 }, { concorrencia: 1.5 }, { tentativas: -1 }]) {
    await assert.rejects(r.executar(consultarPrevisoes(["A"], b.buscar, { ...base, ...extra, relogio: r })), RangeError);
  }
  assert.equal(b.chamadas.length, 0);
});

test("paradas repetidas compartilham uma única consulta", async () => {
  const r = new RelogioFalso();
  const b = criarBuscar(r, { A: [{ demora: 10, valor: 1 }, { demora: 10, valor: 2 }] });
  const res = await r.executar(consultarPrevisoes(["A", "A"], b.buscar, { ...base, concorrencia: 1, relogio: r }));
  assert.deepEqual(res, [{ parada: "A", ok: true, minutos: 1 }, { parada: "A", ok: true, minutos: 1 }]);
  assert.equal(b.chamadas.length, 1);
});

test("NaoEncontrado encerra sem retry nem espera", async () => {
  const r = new RelogioFalso();
  const b = criarBuscar(r, { A: [{ demora: 5, erro: true }, { demora: 5, inexistente: true }, { demora: 5, valor: 1 }] });
  const res = await r.executar(consultarPrevisoes(["A", "B"], b.buscar, { ...base, concorrencia: 1, tentativas: 5, relogio: r }));
  assert.deepEqual(res[0], { parada: "A", ok: false, erro: "inexistente" });
  // A: 0 (falha em 5), espera 50, 55 (inexistente em 60); B começa em 60
  assert.deepEqual(b.chamadas.map((c) => [c.parada, c.inicio]), [["A", 0], ["A", 55], ["B", 60]]);
});

test("valor que não é número finito >= 0 conta como falha", async () => {
  const r = new RelogioFalso();
  const b = criarBuscar(r, {
    A: [{ demora: 5, valor: Number.NaN }, { demora: 5, valor: -1 }, { demora: 5, valor: 0 }],
    B: [{ demora: 5, valor: "3" }, { demora: 5, valor: Infinity }],
  });
  const res = await r.executar(consultarPrevisoes(["A", "B"], b.buscar, { ...base, relogio: r, tentativas: 3 }));
  assert.deepEqual(res, [{ parada: "A", ok: true, minutos: 0 }, { parada: "B", ok: false, erro: "falha" }]);
  assert.deepEqual(b.chamadas.filter((c) => c.parada === "A").map((c) => c.inicio), [0, 55, 160]);
});

test("cenário grande com seed: ordem, contagem de chamadas e concorrência", async () => {
  const r = new RelogioFalso();
  let semente = 12345;
  const aleatorio = () => (semente = (semente * 1103515245 + 12345) % 2147483648) / 2147483648;
  const roteiro: Record<string, Passo[]> = {};
  const distintas = Array.from({ length: 25 }, (_, i) => `P${i}`);
  for (const p of distintas) {
    roteiro[p] = Array.from({ length: 3 }, () => {
      const x = aleatorio();
      if (x < 0.2) return { demora: 10 + Math.floor(aleatorio() * 30), erro: true };
      if (x < 0.25) return { demora: 5, inexistente: true };
      if (x < 0.35) return { demora: 300, valor: 1 };
      return { demora: Math.floor(aleatorio() * 90), valor: Math.floor(aleatorio() * 20) };
    });
  }
  const paradas = Array.from({ length: 80 }, () => distintas[Math.floor(aleatorio() * distintas.length)]);
  const b = criarBuscar(r, roteiro);
  const res = await r.executar(consultarPrevisoes(paradas, b.buscar, { ...base, concorrencia: 4, relogio: r }));
  assert.deepEqual(res.map((x) => x.parada), paradas);
  const primeiro = new Map<string, Resultado>();
  for (const x of res) {
    if (!primeiro.has(x.parada)) primeiro.set(x.parada, x);
    assert.deepEqual(x, primeiro.get(x.parada));
  }
  const ordemInicio = [...new Set(b.chamadas.map((c) => c.parada))];
  assert.deepEqual(ordemInicio, [...new Set(paradas)]);
  for (const [p, x] of primeiro) {
    const n = b.chamadas.filter((c) => c.parada === p).length;
    assert.ok(n >= 1 && n <= 3);
    if (!x.ok && x.erro !== "inexistente") assert.equal(n, 3);
  }
});

// ---- v4d: trim das paradas, cancelamento global, validação dos tempos ----

test("paradas comparadas com trim: uma consulta, texto original no resultado", { timeout: 20000 }, async () => {
  const r = new RelogioFalso();
  const b = criarBuscar(r, { A: [{ demora: 10, valor: 4 }], B: [{ demora: 10, valor: 6 }] });
  const res = await r.executar(consultarPrevisoes([" A", "B ", "A", "  A  "], b.buscar, { ...base, concorrencia: 1, relogio: r }));
  assert.deepEqual(res, [
    { parada: " A", ok: true, minutos: 4 },
    { parada: "B ", ok: true, minutos: 6 },
    { parada: "A", ok: true, minutos: 4 },
    { parada: "  A  ", ok: true, minutos: 4 },
  ]);
  assert.deepEqual(b.chamadas.map((c) => [c.parada, c.inicio]), [["A", 0], ["B", 10]]);
});

test("cancelamento no meio: aborta a tentativa em curso e termina no mesmo instante", { timeout: 20000 }, async () => {
  const r = new RelogioFalso();
  const controle = new AbortController();
  r.dormir(50).then(() => controle.abort());
  const b = criarBuscar(r, {
    A: [{ demora: 20, valor: 7 }],
    B: [{ demora: 1000, valor: 1 }],
    C: [{ demora: 10, valor: 1 }],
    D: [{ demora: 100, valor: 2 }],
  });
  // A 0-20, B 0-1000, C 20-30, D 30-130; E ainda não começou quando o sinal aborta em 50
  const res = await r.executar(consultarPrevisoes(["A", "B", "C", "D", "E", "A"], b.buscar,
    { ...base, concorrencia: 2, timeoutMs: 5000, sinal: controle.signal, relogio: r }));
  assert.deepEqual(res, [
    { parada: "A", ok: true, minutos: 7 },
    { parada: "B", ok: false, erro: "cancelada" },
    { parada: "C", ok: true, minutos: 1 },
    { parada: "D", ok: false, erro: "cancelada" },
    { parada: "E", ok: false, erro: "cancelada" },
    { parada: "A", ok: true, minutos: 7 },
  ]);
  assert.equal(r.agora, 50);
  assert.deepEqual(b.chamadas.map((c) => [c.parada, c.inicio, c.sinal.aborted]),
    [["A", 0, false], ["B", 0, true], ["C", 20, false], ["D", 30, true]]);
});

test("sinal já abortado: nenhuma consulta, vazias continuam inexistentes", { timeout: 20000 }, async () => {
  const r = new RelogioFalso();
  const b = criarBuscar(r, {});
  const controle = new AbortController();
  controle.abort();
  const res = await r.executar(consultarPrevisoes(["A", " ", "A"], b.buscar, { ...base, sinal: controle.signal, relogio: r }));
  assert.deepEqual(res, [
    { parada: "A", ok: false, erro: "cancelada" },
    { parada: " ", ok: false, erro: "inexistente" },
    { parada: "A", ok: false, erro: "cancelada" },
  ]);
  assert.equal(b.chamadas.length, 0);
});

