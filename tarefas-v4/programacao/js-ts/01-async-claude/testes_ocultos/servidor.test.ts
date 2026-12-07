import { test } from "node:test";
import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { CachePrevisoes } from "../cache.ts";
import { MAX_PARADAS, criarServidor, previsoesComCache } from "../servidor.ts";
import type { OpcoesServidor } from "../servidor.ts";

// Relógio que "dorme" só um tique do event loop: timeouts e esperas acontecem logo, sem tempo real.
const relogioInstantaneo = { dormir: (_ms: number) => new Promise<void>((r) => setImmediate(r)) };

function criarBuscar(valores: Record<string, number | "erro" | "nunca" | "inexistente">) {
  const chamadas: string[] = [];
  const buscar = (parada: string, _s: AbortSignal): Promise<number> => {
    chamadas.push(parada);
    const v = valores[parada] ?? 1;
    if (v === "nunca") return new Promise<number>(() => {});
    if (v === "erro") return Promise.reject(new Error("fora do ar"));
    if (v === "inexistente") {
      const e = new Error("não existe");
      e.name = "NaoEncontrado";
      return Promise.reject(e);
    }
    return Promise.resolve(v);
  };
  return { buscar, chamadas };
}

function opcoes(buscar: OpcoesServidor["buscar"], extra: Partial<OpcoesServidor> = {}): OpcoesServidor {
  return { buscar, concorrencia: 2, tentativas: 2, timeoutMs: 1000, esperaBaseMs: 0, cacheMs: 300_000,
           relogio: relogioInstantaneo, ...extra };
}

async function comServidor(op: OpcoesServidor, corpo: (get: (caminho: string, metodo?: string) => Promise<{ status: number; json: any }>) => Promise<void>) {
  const servidor = criarServidor(op);
  await new Promise<void>((r) => servidor.listen(0, "127.0.0.1", r));
  const { port } = servidor.address() as AddressInfo;
  const get = async (caminho: string, metodo = "GET") => {
    const res = await fetch(`http://127.0.0.1:${port}${caminho}`, { method: metodo });
    return { status: res.status, json: await res.json() };
  };
  try {
    await corpo(get);
  } finally {
    await new Promise((r) => servidor.close(r));
  }
}

test("GET /previsoes monta o painel ordenado", async () => {
  const b = criarBuscar({ A: 7, B: 0, C: "erro", D: 2.2 });
  await comServidor(opcoes(b.buscar), async (get) => {
    const r = await get("/previsoes?paradas=A,B,C,D");
    assert.equal(r.status, 200);
    assert.deepEqual(r.json, {
      itens: [
        { parada: "B", texto: "agora", minutos: 0 },
        { parada: "D", texto: "3 min", minutos: 3 },
        { parada: "A", texto: "7 min", minutos: 7 },
        { parada: "C", texto: "indisponível", minutos: null },
      ],
      disponiveis: 3,
      proxima: "B",
    });
  });
});

test("timeout, inexistente e repetidas com trim pela API", async () => {
  const b = criarBuscar({ T: "nunca", X: "inexistente", A: 3 });
  await comServidor(opcoes(b.buscar), async (get) => {
    const r = await get("/previsoes?paradas=" + encodeURIComponent(" A,T,X,A , ,A"));
    assert.equal(r.status, 200);
    assert.deepEqual(r.json.itens.map((i: any) => [i.parada, i.texto]), [
      ["A", "3 min"], ["A", "3 min"], ["A", "3 min"], ["T", "sem resposta"], ["X", "parada inexistente"],
      ["", "parada inexistente"],
    ]);
    assert.deepEqual(b.chamadas.filter((p) => p === "A").length, 1);
    assert.deepEqual(b.chamadas.filter((p) => p === "X").length, 1);
    assert.deepEqual(b.chamadas.filter((p) => p === "T").length, 2);
  });
});

test("cache entre requisições: não busca de novo e desconta minutos", async () => {
  let agora = 0;
  const b = criarBuscar({ A: 10, B: "erro" });
  await comServidor(opcoes(b.buscar, { agora: () => agora }), async (get) => {
    await get("/previsoes?paradas=A,B");
    agora = 125_000;
    const r = await get("/previsoes?paradas=B,A");
    assert.deepEqual(r.json.itens, [
      { parada: "A", texto: "8 min", minutos: 8 },
      { parada: "B", texto: "indisponível", minutos: null },
    ]);
    assert.deepEqual(b.chamadas, ["A", "B", "B", "B", "B"]);
    agora = 300_000;
    await get("/previsoes?paradas=A");
    assert.deepEqual(b.chamadas.slice(-1), ["A"]);
  });
});

test("cada servidor tem o próprio cache", async () => {
  const b = criarBuscar({ A: 4 });
  await comServidor(opcoes(b.buscar, { agora: () => 0 }), async (get) => { await get("/previsoes?paradas=A"); });
  await comServidor(opcoes(b.buscar, { agora: () => 0 }), async (get) => { await get("/previsoes?paradas=A"); });
  assert.deepEqual(b.chamadas, ["A", "A"]);
});

test("erros de requisição: 400, 404, 405 e saúde", async () => {
  const b = criarBuscar({});
  await comServidor(opcoes(b.buscar), async (get) => {
    assert.deepEqual(await get("/saude"), { status: 200, json: { ok: true } });
    for (const caminho of ["/previsoes", "/previsoes?paradas=", "/previsoes?paradas=%20%20",
                           "/previsoes?paradas=" + Array.from({ length: MAX_PARADAS + 1 }, (_, i) => `P${i}`).join(",")]) {
      const r = await get(caminho);
      assert.equal(r.status, 400, caminho);
      assert.equal(typeof r.json.erro, "string");
    }
    assert.equal((await get("/outra")).status, 404);
    assert.equal((await get("/previsoes?paradas=A", "POST")).status, 405);
    assert.equal(b.chamadas.length, 0);
  });
});

test("limite de paradas é inclusivo", async () => {
  const b = criarBuscar({});
  await comServidor(opcoes(b.buscar), async (get) => {
    const lista = Array.from({ length: MAX_PARADAS }, (_, i) => `P${i}`).join(",");
    const r = await get("/previsoes?paradas=" + lista);
    assert.equal(r.status, 200);
    assert.equal(r.json.disponiveis, MAX_PARADAS);
  });
});

test("opções inválidas viram 500 sem chamar buscar", async () => {
  const b = criarBuscar({});
  await comServidor(opcoes(b.buscar, { concorrencia: 0 }), async (get) => {
    const r = await get("/previsoes?paradas=A");
    assert.equal(r.status, 500);
    assert.equal(typeof r.json.erro, "string");
  });
  assert.equal(b.chamadas.length, 0);
});

test("previsoesComCache: só as pendentes vão para uma consulta, na ordem", async () => {
  let agora = 0;
  const cache = new CachePrevisoes(600_000, () => agora);
  cache.guardar("B", 6);
  cache.guardar("D", 1);
  agora = 60_000;
  const b = criarBuscar({ A: 2, C: "erro" });
  const r = await previsoesComCache(["A", " B", "C", "D", "A"], cache, opcoes(b.buscar, { tentativas: 1 }));
  assert.deepEqual(r, [
    { parada: "A", ok: true, minutos: 2 },
    { parada: " B", ok: true, minutos: 5 },
    { parada: "C", ok: false, erro: "falha" },
    { parada: "D", ok: true, minutos: 0 },
    { parada: "A", ok: true, minutos: 2 },
  ]);
  assert.deepEqual(b.chamadas, ["A", "C"]);
  assert.equal(cache.tamanho, 3);
  assert.equal(cache.obter("A"), 2);
});

test("previsoesComCache: falhas não entram no cache e vazia não consulta o cache", async () => {
  const cache = new CachePrevisoes(600_000, () => 0);
  const b = criarBuscar({ A: "erro" });
  await previsoesComCache(["A", "  "], cache, opcoes(b.buscar, { tentativas: 1 }));
  assert.equal(cache.tamanho, 0);
  await previsoesComCache(["A"], cache, opcoes(b.buscar, { tentativas: 1 }));
  assert.deepEqual(b.chamadas, ["A", "A"]);
});

test("previsoesComCache repassa as opções de consulta (concorrência e tentativas)", async () => {
  const cache = new CachePrevisoes(1000, () => 0);
  let ativos = 0;
  let maximo = 0;
  const chamadas: string[] = [];
  const buscar = async (p: string): Promise<number> => {
    chamadas.push(p);
    ativos++;
    maximo = Math.max(maximo, ativos);
    await Promise.resolve();
    ativos--;
    if (p === "F") throw new Error("x");
    return 1;
  };
  const r = await previsoesComCache(["A", "B", "C", "F"], cache, opcoes(buscar, { concorrencia: 1, tentativas: 3 }));
  assert.equal(maximo, 1);
  assert.deepEqual(chamadas, ["A", "B", "C", "F", "F", "F"]);
  assert.deepEqual(r[3], { parada: "F", ok: false, erro: "falha" });
});
