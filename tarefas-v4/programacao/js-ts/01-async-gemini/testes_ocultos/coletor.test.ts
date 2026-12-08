import test from "node:test";
import assert from "node:assert/strict";
import {
  ErroAbortado,
  ErroTimeout,
  ErroValidacao,
  normalizarChave,
  normalizarErro,
  prepararPlano,
  type PoliticaExecucao,
  type Relogio,
  type TarefaNormalizada,
} from "../normalizador.ts";
import { calcularBackoffMs, executarTarefa, type ContextoExecucao, type DesfechoExecucao } from "../executor.ts";
import { consolidarResultados } from "../agregador.ts";
import { coletarEstacoes, type MetricasColeta } from "../coletor.ts";

class RelogioFalso implements Relogio {
  private tempo = 0;
  private proxId = 1;
  private timers = new Map<number, { quando: number; fn: () => void }>();

  agora(): number { return this.tempo; }

  agendar(ms: number, fn: () => void): () => void {
    const id = this.proxId++;
    this.timers.set(id, { quando: this.tempo + Math.max(0, ms), fn });
    return () => { this.timers.delete(id); };
  }

  get pendentes(): number { return this.timers.size; }

  async avancar(ms: number): Promise<void> {
    const alvo = this.tempo + ms;
    while (true) {
      await drenarMicrotasks();
      let menorId: number | null = null;
      let menorQuando = Infinity;
      for (const [id, t] of this.timers.entries()) {
        if (t.quando <= alvo && t.quando < menorQuando) {
          menorQuando = t.quando;
          menorId = id;
        }
      }
      if (menorId === null) break;
      const item = this.timers.get(menorId)!;
      this.timers.delete(menorId);
      this.tempo = item.quando;
      item.fn();
    }
    this.tempo = alvo;
    await drenarMicrotasks();
  }
}

async function drenarMicrotasks(voltas = 12): Promise<void> {
  for (let i = 0; i < voltas; i += 1) await Promise.resolve();
}

function politicaBase(relogio: Relogio, extra: Partial<PoliticaExecucao> = {}): PoliticaExecucao {
  return {
    concorrencia: 2,
    timeoutMs: 100,
    maxTentativas: 3,
    backoffBaseMs: 20,
    relogio,
    deveRetentar: () => true,
    ...extra,
  };
}

// =============================================================================
// ETAPA 1 — normalizador.ts (4 testes isolados)
// =============================================================================

test("etapa1: normalizarChave (NFC, espaços, casefold) e normalizarErro", () => {
  assert.equal(normalizarChave("  Cafe\u0301\t\n  Norte  "), "caf\u00E9 norte");
  const original = new TypeError("falha");
  assert.strictEqual(normalizarErro(original), original);
  const envolvido = normalizarErro("erro textual");
  assert.ok(envolvido instanceof Error);
  assert.equal(envolvido.message, "erro textual");
});

test("etapa1: prepararPlano ordena por prioridade desc, id lexicografico e indice", () => {
  const noop = async () => 1;
  const plano = prepararPlano([
    { id: "B", prioridade: 5, executar: noop },
    { id: "A", prioridade: 5, executar: noop },
    { id: "Z", prioridade: 10, executar: noop },
    { id: "A", prioridade: 5, executar: noop },
    { id: "a", prioridade: 5, executar: noop },
    { id: "ZERO", executar: noop },
    { id: "NEG", prioridade: -2, executar: noop },
  ], { concorrencia: 2, timeoutMs: 50, maxTentativas: 1, backoffBaseMs: 0 });

  assert.equal(plano.totalTarefas, 7);
  assert.deepEqual(
    plano.lideres.map((l) => `${l.indice}:${l.id}`),
    ["2:Z", "1:A", "3:A", "0:B", "4:a", "5:ZERO", "6:NEG"],
  );
});

test("etapa1: prepararPlano coalescencia por chaveIdempotencia normalizada elege lider por precedencia", () => {
  const noop = async () => "ok";
  const plano = prepararPlano([
    { id: "seg-1", prioridade: 1, chaveIdempotencia: "  Estac\u0327a\u0303o  1 ", grupo: "  Sul ", executar: noop },
    { id: "lider", prioridade: 5, chaveIdempotencia: "esta\u00E7\u00E3o\t1", grupo: "sul", executar: noop },
    { id: "seg-2", prioridade: 5, chaveIdempotencia: "ESTA\u00C7\u00C3O 1", executar: noop },
  ], { concorrencia: 1, timeoutMs: 50, maxTentativas: 1, backoffBaseMs: 0 });

  assert.equal(plano.lideres.length, 1);
  assert.equal(plano.lideres[0].id, "lider");
  assert.equal(plano.lideres[0].indice, 1);
  assert.equal(plano.lideres[0].grupoNorm, "sul");
  assert.deepEqual(plano.lideres[0].seguidores, [
    { indice: 2, id: "seg-2" },
    { indice: 0, id: "seg-1" },
  ]);
});

test("etapa1: prepararPlano rejeita opcoes e tarefas invalidas com ErroValidacao", () => {
  const ok = [{ id: "a", executar: async () => 1 }];
  const base = { concorrencia: 1, timeoutMs: 10, maxTentativas: 1, backoffBaseMs: 0 };

  assert.throws(() => prepararPlano(ok, { ...base, concorrencia: 0 }), ErroValidacao);
  assert.throws(() => prepararPlano(ok, { ...base, timeoutMs: 0 }), ErroValidacao);
  assert.throws(() => prepararPlano(ok, { ...base, maxTentativas: 1.5 }), ErroValidacao);
  assert.throws(() => prepararPlano(ok, { ...base, backoffBaseMs: -1 }), ErroValidacao);
  assert.throws(() => prepararPlano(ok, { ...base, backoffMaxMs: -1 }), ErroValidacao);
  assert.throws(() => prepararPlano(ok, { ...base, prazoGlobalMs: 0 }), ErroValidacao);
  assert.throws(() => prepararPlano(ok, { ...base, concorrenciaPorGrupo: 0 }), ErroValidacao);
  assert.throws(() => prepararPlano([{ id: "", executar: async () => 1 }], base), ErroValidacao);
  assert.throws(() => prepararPlano([{ id: "x", grupo: "  \t ", executar: async () => 1 }], base), ErroValidacao);
  assert.throws(() => prepararPlano([{ id: "x", chaveIdempotencia: "   ", executar: async () => 1 }], base), ErroValidacao);
  assert.throws(() => prepararPlano([{ id: "x", prioridade: Number.NaN, executar: async () => 1 }], base), ErroValidacao);
});

// =============================================================================
// ETAPA 2 — executor.ts (4 testes isolados)
// =============================================================================

test("etapa2: calcularBackoffMs exponencial e limite backoffMaxMs", () => {
  assert.equal(calcularBackoffMs(1, 20), 20);
  assert.equal(calcularBackoffMs(2, 20), 40);
  assert.equal(calcularBackoffMs(3, 20), 80);
  assert.equal(calcularBackoffMs(4, 20, 50), 50);
  assert.equal(calcularBackoffMs(1, 0, 10), 0);
});

test("etapa2: executarTarefa faz retry com backoff e aborta sinalTentativa em timeout", async () => {
  const relogio = new RelogioFalso();
  const ac = new AbortController();
  const ctx: ContextoExecucao = { inicioMs: 0, sinalGlobal: ac.signal, motivoEncerramento: () => null };
  const abortados: boolean[] = [];
  const tempos: number[] = [];

  const tarefa: TarefaNormalizada<string> = {
    indice: 0,
    id: "est-1",
    prioridade: 0,
    seguidores: [],
    executar: (tentativa, sinal) => {
      tempos.push(relogio.agora());
      if (tentativa === 1) {
        return new Promise<string>(() => {
          sinal?.addEventListener("abort", () => abortados.push(true), { once: true });
        });
      }
      if (tentativa === 2) {
        throw "erro sincrono";
      }
      return Promise.resolve("ok-3");
    },
  };

  const p = executarTarefa(tarefa, politicaBase(relogio, { timeoutMs: 50, backoffBaseMs: 30, backoffMaxMs: 40, maxTentativas: 3 }), ctx);
  await relogio.avancar(50);  // timeout tentativa 1 -> agenda backoff 30ms (50..80)
  await relogio.avancar(30);  // tentativa 2 falha sincrono -> agenda backoff min(60,40)=40ms (80..120)
  await relogio.avancar(40);  // tentativa 3 sucesso
  const res = await p;

  assert.equal(res.ok, true);
  if (res.ok) {
    assert.equal(res.valor, "ok-3");
    assert.equal(res.tentativas, 3);
    assert.equal(res.encerramentoGlobal, null);
  }
  assert.deepEqual(abortados, [true]);
  assert.deepEqual(tempos, [0, 80, 120]);
  assert.equal(relogio.pendentes, 0);
});

test("etapa2: executarTarefa respeita deveRetentar false, excecao em deveRetentar e ErroAbortado", async () => {
  const relogio = new RelogioFalso();
  const ctx: ContextoExecucao = { inicioMs: 0, sinalGlobal: new AbortController().signal, motivoEncerramento: () => null };
  const erroOrig = new Error("permanente");

  const t1: TarefaNormalizada<number> = {
    indice: 0, id: "t1", prioridade: 0, seguidores: [],
    executar: async () => { throw erroOrig; },
  };
  const d1 = await executarTarefa(t1, politicaBase(relogio, { deveRetentar: () => { throw new Error("bug callback"); } }), ctx);
  assert.equal(d1.ok, false);
  if (!d1.ok) {
    assert.strictEqual(d1.erro, erroOrig);
    assert.equal(d1.tentativas, 1);
    assert.equal(d1.encerramentoGlobal, null);
  }

  const t2: TarefaNormalizada<number> = {
    indice: 1, id: "t2", prioridade: 0, seguidores: [],
    executar: async () => { throw new ErroAbortado("interno"); },
  };
  const d2 = await executarTarefa(t2, politicaBase(relogio, { maxTentativas: 4 }), ctx);
  assert.equal(d2.ok, false);
  if (!d2.ok) {
    assert.ok(d2.erro instanceof ErroAbortado);
    assert.equal(d2.tentativas, 1);
    assert.equal(d2.encerramentoGlobal, null);
  }
});

test("etapa2: executarTarefa nao agenda backoff no limite exato de prazoGlobalMs", async () => {
  const relogio = new RelogioFalso();
  const ctx: ContextoExecucao = { inicioMs: 0, sinalGlobal: new AbortController().signal, motivoEncerramento: () => null };
  let chamadas = 0;

  const tarefa: TarefaNormalizada<number> = {
    indice: 0, id: "prazo", prioridade: 0, seguidores: [],
    executar: async () => { chamadas += 1; throw new Error("falhou"); },
  };
  // agora=0, delay=50, inicio+prazoGlobalMs = 50 -> 0 + 50 >= 50 -> encerra imediatamente sem timer
  const d = await executarTarefa(tarefa, politicaBase(relogio, { backoffBaseMs: 50, prazoGlobalMs: 50, maxTentativas: 3 }), ctx);
  assert.equal(chamadas, 1);
  assert.equal(d.ok, false);
  if (!d.ok) {
    assert.ok(d.erro instanceof ErroTimeout);
    assert.equal(d.encerramentoGlobal, "prazo");
    assert.equal(d.tentativas, 1);
  }
  assert.equal(relogio.pendentes, 0);
});

// =============================================================================
// ETAPA 3 — agregador.ts (3 testes isolados)
// =============================================================================

test("etapa3: consolidarResultados reconstroi ordem original e propaga sucesso/erro aos seguidores", () => {
  const noop = async () => 0;
  const lideres: TarefaNormalizada<number>[] = [
    { indice: 2, id: "L1", prioridade: 10, seguidores: [{ indice: 0, id: "S1" }], executar: noop },
    { indice: 1, id: "L2", prioridade: 1, seguidores: [{ indice: 3, id: "S2" }], executar: noop },
  ];
  const erroL2 = new Error("falha-l2");
  const desfechos: DesfechoExecucao<number>[] = [
    { indice: 2, id: "L1", ok: true, valor: 42, tentativas: 2, encerramentoGlobal: null },
    { indice: 1, id: "L2", ok: false, erro: erroL2, tentativas: 3, encerramentoGlobal: null },
  ];

  let metricasRecebidas: MetricasColeta | null = null;
  const rel = consolidarResultados(4, lideres, desfechos, 2, (m) => {
    metricasRecebidas = { ...m };
    m.sucessos = 999; // mutação não deve afetar retorno
  });

  assert.deepEqual(rel.resultados.map((r) => [r.id, r.ok, r.tentativas, r.reutilizado]), [
    ["S1", true, 0, true],
    ["L2", false, 3, false],
    ["L1", true, 2, false],
    ["S2", false, 0, true],
  ]);
  assert.deepEqual(rel.metricas, {
    totalTarefas: 4, executadas: 2, reutilizadas: 2, sucessos: 2, falhas: 2, tentativasTotais: 5, picoConcorrencia: 2,
  });
  assert.deepEqual(metricasRecebidas, rel.metricas);
});

test("etapa3: consolidarResultados sob encerramentoGlobal marca seguidores com reutilizado false e ignora erro em aoFinalizar", () => {
  const noop = async () => 0;
  const lideres: TarefaNormalizada<number>[] = [
    { indice: 0, id: "L1", prioridade: 5, seguidores: [{ indice: 1, id: "S1" }], executar: noop },
  ];
  const desfechos: DesfechoExecucao<number>[] = [
    { indice: 0, id: "L1", ok: false, erro: new ErroAbortado(), tentativas: 1, encerramentoGlobal: "abort" },
  ];
  const rel = consolidarResultados(2, lideres, desfechos, 1, () => { throw new Error("callback explodiu"); });
  assert.equal(rel.resultados[1].ok, false);
  assert.equal(rel.resultados[1].reutilizado, false);
  assert.equal(rel.resultados[1].tentativas, 0);
  if (!rel.resultados[1].ok) assert.ok(rel.resultados[1].erro instanceof ErroAbortado);
  assert.equal(rel.metricas.reutilizadas, 0);
  assert.equal(rel.metricas.executadas, 1);
});

test("etapa3: consolidarResultados valida integridade de indices e desfechos", () => {
  const noop = async () => 0;
  const lider: TarefaNormalizada<number> = { indice: 0, id: "L", prioridade: 0, seguidores: [], executar: noop };
  assert.throws(() => consolidarResultados(-1, [], [], 0), ErroValidacao);
  assert.throws(() => consolidarResultados(1, [lider], [], 0), ErroValidacao);
  assert.throws(() => consolidarResultados(2, [lider], [{ indice: 0, id: "L", ok: true, valor: 1, tentativas: 1, encerramentoGlobal: null }], 1), ErroValidacao);
});

// =============================================================================
// INTEGRAÇÃO — coletor.ts ponta a ponta (11 testes)
// =============================================================================

test("integracao: preserva ordem de entrada mesmo concluindo fora de ordem", async () => {
  const relogio = new RelogioFalso();
  const p = coletarEstacoes([
    { id: "lenta", executar: () => new Promise<string>((r) => { relogio.agendar(40, () => r("L")); }) },
    { id: "rapida", executar: () => new Promise<string>((r) => { relogio.agendar(10, () => r("R")); }) },
  ], { concorrencia: 2, timeoutMs: 100, maxTentativas: 1, backoffBaseMs: 0, relogio });

  await relogio.avancar(50);
  const res = await p;
  assert.deepEqual(res, [
    { id: "lenta", ok: true, valor: "L", tentativas: 1, reutilizado: false },
    { id: "rapida", ok: true, valor: "R", tentativas: 1, reutilizado: false },
  ]);
});

test("integracao: respeita concorrencia global e registra picoConcorrencia", async () => {
  const relogio = new RelogioFalso();
  let ativas = 0;
  let picoObs = 0;
  let metricas!: MetricasColeta;

  const tarefas = Array.from({ length: 6 }, (_, i) => ({
    id: `t${i}`,
    executar: () => new Promise<number>((resolve) => {
      ativas += 1;
      picoObs = Math.max(picoObs, ativas);
      relogio.agendar(20, () => { ativas -= 1; resolve(i); });
    }),
  }));

  const p = coletarEstacoes(tarefas, {
    concorrencia: 2, timeoutMs: 100, maxTentativas: 1, backoffBaseMs: 0, relogio,
    aoFinalizar: (m) => { metricas = m; },
  });
  await relogio.avancar(100);
  const res = await p;
  assert.equal(picoObs, 2);
  assert.equal(metricas.picoConcorrencia, 2);
  assert.equal(res.filter((r) => r.ok).length, 6);
});

test("integracao: concorrenciaPorGrupo evita head-of-line blocking com normalizacao NFC e tarefas sem grupo livres", async () => {
  const relogio = new RelogioFalso();
  const iniciadas: string[] = [];

  const tarefas = [
    { id: "g1", prioridade: 10, grupo: "  Regia\u0303o A ", executar: () => new Promise<string>((r) => { iniciadas.push("g1"); relogio.agendar(50, () => r("g1")); }) },
    { id: "g2", prioridade: 9, grupo: "regi\u00E3o\ta", executar: () => new Promise<string>((r) => { iniciadas.push("g2"); relogio.agendar(10, () => r("g2")); }) },
    { id: "livre", prioridade: 1, executar: () => new Promise<string>((r) => { iniciadas.push("livre"); relogio.agendar(10, () => r("livre")); }) },
  ];

  const p = coletarEstacoes(tarefas, {
    concorrencia: 2, concorrenciaPorGrupo: 1, timeoutMs: 100, maxTentativas: 1, backoffBaseMs: 0, relogio,
  });
  await drenarMicrotasks();
  // g2 pertence ao mesmo grupo normalizado de g1 -> deve pular g2 e iniciar "livre"
  assert.deepEqual(iniciadas, ["g1", "livre"]);
  await relogio.avancar(70);
  await p;
  assert.deepEqual(iniciadas, ["g1", "livre", "g2"]);
});

test("integracao: coalescencia compartilha sucesso e erro sem ocupar vaga extra", async () => {
  const relogio = new RelogioFalso();
  let execOk = 0;
  let execErr = 0;
  let metricas!: MetricasColeta;

  const p = coletarEstacoes([
    { id: "ok-seg", prioridade: 1, chaveIdempotencia: "  k1 ", executar: async () => { execOk += 1; return "errado"; } },
    { id: "ok-lid", prioridade: 5, chaveIdempotencia: "K1", executar: async () => { execOk += 1; return "certo"; } },
    { id: "err-lid", prioridade: 5, chaveIdempotencia: "k2", executar: async () => { execErr += 1; throw new Error("boom"); } },
    { id: "err-seg", prioridade: 1, chaveIdempotencia: " K2 ", executar: async () => { execErr += 1; return "nunca"; } },
  ], {
    concorrencia: 2, timeoutMs: 100, maxTentativas: 1, backoffBaseMs: 0, relogio,
    aoFinalizar: (m) => { metricas = m; },
  });

  const res = await p;
  assert.equal(execOk, 1);
  assert.equal(execErr, 1);
  assert.equal(res[0].ok && res[0].valor, "certo");
  assert.equal(res[0].reutilizado, true);
  assert.equal(res[1].reutilizado, false);
  assert.equal(res[3].ok, false);
  assert.equal(res[3].reutilizado, true);
  assert.equal(metricas.executadas, 2);
  assert.equal(metricas.reutilizadas, 2);
});

test("integracao: backoff mantem vaga de concorrencia ocupada", async () => {
  const relogio = new RelogioFalso();
  const eventos: string[] = [];

  const p = coletarEstacoes([
    {
      id: "retry",
      prioridade: 10,
      executar: async (t) => {
        eventos.push(`retry:${t}@${relogio.agora()}`);
        if (t === 1) throw new Error("temp");
        return "ok";
      },
    },
    {
      id: "segunda",
      prioridade: 1,
      executar: async () => {
        eventos.push(`segunda@${relogio.agora()}`);
        return "ok2";
      },
    },
  ], { concorrencia: 1, timeoutMs: 100, maxTentativas: 2, backoffBaseMs: 30, relogio });

  await relogio.avancar(40);
  await p;
  assert.deepEqual(eventos, ["retry:1@0", "retry:2@30", "segunda@30"]);
});

test("integracao: prazoGlobalMs encerra fila e tarefas em voo e limpa timers", async () => {
  const relogio = new RelogioFalso();
  let abortada = false;

  const p = coletarEstacoes([
    {
      id: "voo",
      prioridade: 10,
      chaveIdempotencia: "c1",
      executar: (_t, sinal) => new Promise<string>(() => {
        sinal?.addEventListener("abort", () => { abortada = true; }, { once: true });
      }),
    },
    { id: "seg", prioridade: 1, chaveIdempotencia: "c1", executar: async () => "nunca" },
    { id: "fila", prioridade: 0, executar: async () => "nunca" },
  ], { concorrencia: 1, timeoutMs: 200, prazoGlobalMs: 50, maxTentativas: 2, backoffBaseMs: 10, relogio });

  await relogio.avancar(50);
  const res = await p;
  assert.equal(abortada, true);
  assert.equal(relogio.pendentes, 0);
  for (const r of res) {
    assert.equal(r.ok, false);
    assert.equal(r.reutilizado, false);
    if (!r.ok) assert.ok(r.erro instanceof ErroTimeout);
  }
});

test("integracao: cancelamento via opcoes.sinal vence prazoGlobalMs e aborta em voo", async () => {
  const relogio = new RelogioFalso();
  const ac = new AbortController();
  let abortouTentativa = false;

  const p = coletarEstacoes([
    {
      id: "t1",
      executar: (_t, sinal) => new Promise<string>(() => {
        sinal?.addEventListener("abort", () => { abortouTentativa = true; }, { once: true });
      }),
    },
    { id: "t2", executar: async () => "nunca" },
  ], { concorrencia: 1, timeoutMs: 200, prazoGlobalMs: 100, maxTentativas: 2, backoffBaseMs: 10, relogio, sinal: ac.signal });

  await relogio.avancar(30);
  ac.abort();
  await drenarMicrotasks();
  const res = await p;

  assert.equal(abortouTentativa, true);
  assert.equal(relogio.pendentes, 0);
  assert.equal(res[0].ok, false);
  if (!res[0].ok) assert.ok(res[0].erro instanceof ErroAbortado);
  assert.equal(res[1].ok, false);
  if (!res[1].ok) assert.ok(res[1].erro instanceof ErroAbortado);
});

test("integracao: sinal pre-abortado nao executa tarefas e marca reutilizado false", async () => {
  const ac = new AbortController();
  ac.abort();
  let rodou = false;
  let metricas!: MetricasColeta;

  const res = await coletarEstacoes([
    { id: "a", chaveIdempotencia: "k", executar: async () => { rodou = true; return 1; } },
    { id: "b", chaveIdempotencia: "k", executar: async () => { rodou = true; return 2; } },
  ], { concorrencia: 2, timeoutMs: 50, maxTentativas: 1, backoffBaseMs: 0, sinal: ac.signal, aoFinalizar: (m) => { metricas = m; } });

  assert.equal(rodou, false);
  assert.equal(metricas.executadas, 0);
  assert.equal(metricas.reutilizadas, 0);
  assert.equal(metricas.falhas, 2);
  for (const r of res) {
    assert.equal(r.ok, false);
    assert.equal(r.tentativas, 0);
    assert.equal(r.reutilizado, false);
    if (!r.ok) assert.ok(r.erro instanceof ErroAbortado);
  }
});

test("integracao: lista vazia retorna [] e zera metricas", async () => {
  let metricas!: MetricasColeta;
  const res = await coletarEstacoes([], {
    concorrencia: 2, timeoutMs: 50, maxTentativas: 1, backoffBaseMs: 0,
    aoFinalizar: (m) => { metricas = m; },
  });
  assert.deepEqual(res, []);
  assert.deepEqual(metricas, {
    totalTarefas: 0, executadas: 0, reutilizadas: 0, sucessos: 0, falhas: 0, tentativasTotais: 0, picoConcorrencia: 0,
  });
});

test("integracao: validacao invalida rejeita com ErroValidacao sem executar nem chamar aoFinalizar", async () => {
  let rodou = false;
  let finalizou = false;
  await assert.rejects(
    () => coletarEstacoes(
      [{ id: "ok", executar: async () => { rodou = true; return 1; } }],
      { concorrencia: 0, timeoutMs: 50, maxTentativas: 1, backoffBaseMs: 0, aoFinalizar: () => { finalizou = true; } },
    ),
    ErroValidacao,
  );
  assert.equal(rodou, false);
  assert.equal(finalizou, false);
});

test("integracao: cancela prazoGlobalMs quando conclui rapido", async () => {
  const relogio = new RelogioFalso();
  const res = await coletarEstacoes(
    [{ id: "rapida", executar: async () => 123 }],
    { concorrencia: 1, timeoutMs: 500, prazoGlobalMs: 1000, maxTentativas: 1, backoffBaseMs: 0, relogio },
  );
  assert.equal(res[0].ok && res[0].valor, 123);
  assert.equal(relogio.pendentes, 0);
});
