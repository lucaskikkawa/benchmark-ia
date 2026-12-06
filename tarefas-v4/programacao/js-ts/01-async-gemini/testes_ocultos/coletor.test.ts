import test from "node:test";
import assert from "node:assert/strict";
import { setImmediate } from "node:timers/promises";
import {
  coletarEstacoes,
  ErroAbortado,
  ErroTimeout,
  type Relogio,
  type TarefaEstacao,
} from "../coletor.ts";

interface TimerFalso {
  id: number;
  em: number;
  fn: () => void;
  ativo: boolean;
}

class RelogioFalso implements Relogio {
  tempo = 0;
  private seq = 0;
  private timers: TimerFalso[] = [];

  agora(): number {
    return this.tempo;
  }

  agendar(ms: number, fn: () => void): () => void {
    this.seq += 1;
    const t: TimerFalso = { id: this.seq, em: this.tempo + ms, fn, ativo: true };
    this.timers.push(t);
    return () => {
      t.ativo = false;
    };
  }

  ativos(): number {
    return this.timers.filter((t) => t.ativo).length;
  }

  async avancar(ms: number): Promise<void> {
    const destino = this.tempo + ms;
    await setImmediate();
    while (true) {
      const pendentes = this.timers
        .filter((t) => t.ativo && t.em <= destino)
        .sort((a, b) => a.em - b.em || a.id - b.id);
      if (pendentes.length === 0) break;
      const prox = pendentes[0];
      this.tempo = prox.em;
      prox.ativo = false;
      prox.fn();
      await setImmediate();
    }
    this.tempo = destino;
  }
}

test("preserva ordem de entrada mesmo com conclusoes fora de ordem", async () => {
  const relogio = new RelogioFalso();
  const atrasos = [300, 50, 150, 10];
  const tarefas: TarefaEstacao<string>[] = atrasos.map((ms, i) => ({
    id: `EST-${i}`,
    executar: () =>
      new Promise((resolve) => {
        relogio.agendar(ms, () => resolve(`ok-${i}`));
      }),
  }));

  const prom = coletarEstacoes(tarefas, {
    concorrencia: 4,
    timeoutMs: 1000,
    maxTentativas: 1,
    backoffBaseMs: 10,
    relogio,
  });

  await relogio.avancar(400);
  const res = await prom;
  assert.deepEqual(
    res.map((r) => (r.ok ? [r.id, r.valor, r.tentativas] : [r.id, "ERR", r.tentativas])),
    [
      ["EST-0", "ok-0", 1],
      ["EST-1", "ok-1", 1],
      ["EST-2", "ok-2", 1],
      ["EST-3", "ok-3", 1],
    ],
  );
  assert.equal(relogio.ativos(), 0);
});

test("respeita limite estrito de concorrencia", async () => {
  const relogio = new RelogioFalso();
  let emVoo = 0;
  let pico = 0;

  const tarefas: TarefaEstacao<number>[] = Array.from({ length: 8 }, (_, i) => ({
    id: `E${i}`,
    executar: () =>
      new Promise((resolve) => {
        emVoo += 1;
        pico = Math.max(pico, emVoo);
        relogio.agendar(100, () => {
          emVoo -= 1;
          resolve(i);
        });
      }),
  }));

  const prom = coletarEstacoes(tarefas, {
    concorrencia: 3,
    timeoutMs: 500,
    maxTentativas: 1,
    backoffBaseMs: 50,
    relogio,
  });

  await relogio.avancar(400);
  const res = await prom;
  assert.equal(pico, 3);
  assert.equal(res.length, 8);
  assert.ok(res.every((r) => r.ok));
});

test("retry com backoff exponencial no relogio falso", async () => {
  const relogio = new RelogioFalso();
  const instantes: number[] = [];

  const tarefas: TarefaEstacao<string>[] = [
    {
      id: "SERRA",
      executar: async (tentativa) => {
        instantes.push(relogio.agora());
        if (tentativa < 3) {
          throw new Error(`falha-${tentativa}`);
        }
        return "22.5C";
      },
    },
  ];

  const prom = coletarEstacoes(tarefas, {
    concorrencia: 1,
    timeoutMs: 500,
    maxTentativas: 4,
    backoffBaseMs: 100,
    relogio,
  });

  // t=0 falha 1 -> backoff 100 -> t=100 falha 2 -> backoff 200 -> t=300 sucesso
  await relogio.avancar(350);
  const [r] = await prom;
  assert.equal(r.ok, true);
  if (r.ok) {
    assert.equal(r.valor, "22.5C");
    assert.equal(r.tentativas, 3);
  }
  assert.deepEqual(instantes, [0, 100, 300]);
  assert.equal(relogio.ativos(), 0);
});

test("timeout por tentativa dispara ErroTimeout e permite retry bem-sucedido", async () => {
  const relogio = new RelogioFalso();
  const tarefas: TarefaEstacao<string>[] = [
    {
      id: "LENTA",
      executar: (tentativa) =>
        new Promise((resolve) => {
          const duracao = tentativa === 1 ? 500 : 40;
          relogio.agendar(duracao, () => resolve(`v-${tentativa}`));
        }),
    },
  ];

  const prom = coletarEstacoes(tarefas, {
    concorrencia: 1,
    timeoutMs: 100,
    maxTentativas: 2,
    backoffBaseMs: 50,
    relogio,
  });

  // t=100 timeout tentativa 1 -> backoff 50 -> t=150 tentativa 2 -> t=190 sucesso!
  // t=500 promessa antiga da tentativa 1 resolve tarde e deve ser ignorada!
  await relogio.avancar(600);
  const [r] = await prom;
  assert.equal(r.ok, true);
  if (r.ok) {
    assert.equal(r.valor, "v-2");
    assert.equal(r.tentativas, 2);
  }
});

test("rejeicao tardia apos timeout nao causa unhandledRejection", async () => {
  const relogio = new RelogioFalso();
  let rejeicoesNaoTratadas = 0;
  const onUnhandled = () => {
    rejeicoesNaoTratadas += 1;
  };
  process.on("unhandledRejection", onUnhandled);
  try {
    const tarefas: TarefaEstacao<string>[] = [
      {
        id: "TARDIA",
        executar: () =>
          new Promise((_, reject) => {
            relogio.agendar(300, () => reject(new Error("erro tardio")));
          }),
      },
    ];

    const prom = coletarEstacoes(tarefas, {
      concorrencia: 1,
      timeoutMs: 100,
      maxTentativas: 1,
      backoffBaseMs: 10,
      relogio,
    });

    await relogio.avancar(400);
    const [r] = await prom;
    assert.equal(r.ok, false);
    if (!r.ok) {
      assert.ok(r.erro instanceof ErroTimeout);
    }
    assert.equal(rejeicoesNaoTratadas, 0);
  } finally {
    process.off("unhandledRejection", onUnhandled);
  }
});

test("cancela timer de timeout quando tentativa resolve rapido (sem vazamento)", async () => {
  const relogio = new RelogioFalso();
  const tarefas: TarefaEstacao<number>[] = [
    { id: "A", executar: async () => 1 },
    { id: "B", executar: async () => 2 },
  ];
  const res = await coletarEstacoes(tarefas, {
    concorrencia: 2,
    timeoutMs: 5000,
    maxTentativas: 1,
    backoffBaseMs: 100,
    relogio,
  });
  assert.equal(res.length, 2);
  assert.equal(relogio.ativos(), 0);
});

test("deveRetentar false interrompe imediatamente sem novas tentativas", async () => {
  const relogio = new RelogioFalso();
  let chamadas = 0;
  const tarefas: TarefaEstacao<string>[] = [
    {
      id: "AUTH",
      executar: async () => {
        chamadas += 1;
        throw new Error("FATAL");
      },
    },
  ];
  const [r] = await coletarEstacoes(tarefas, {
    concorrencia: 1,
    timeoutMs: 100,
    maxTentativas: 5,
    backoffBaseMs: 100,
    relogio,
    deveRetentar: (e) => !(e instanceof Error && e.message === "FATAL"),
  });
  assert.equal(r.ok, false);
  assert.equal(chamadas, 1);
  assert.equal(r.tentativas, 1);
});

test("isolamento de falhas: uma estacao falhando nao impede outras", async () => {
  const relogio = new RelogioFalso();
  const tarefas: TarefaEstacao<string>[] = [
    { id: "OK1", executar: async () => "sol" },
    { id: "FAIL", executar: async () => { throw new Error("sensor offline"); } },
    { id: "OK2", executar: async () => "chuva" },
  ];

  const prom = coletarEstacoes(tarefas, {
    concorrencia: 2,
    timeoutMs: 100,
    maxTentativas: 2,
    backoffBaseMs: 25,
    relogio,
  });
  await relogio.avancar(100);
  const res = await prom;
  assert.equal(res[0].ok, true);
  assert.equal(res[1].ok, false);
  assert.equal(res[1].tentativas, 2);
  assert.equal(res[2].ok, true);
});

test("sinal ja abortado antes de iniciar nao chama executar", async () => {
  const relogio = new RelogioFalso();
  const ac = new AbortController();
  ac.abort();
  let chamadas = 0;
  const tarefas: TarefaEstacao<string>[] = [
    { id: "E1", executar: async () => { chamadas += 1; return "x"; } },
    { id: "E2", executar: async () => { chamadas += 1; return "y"; } },
  ];
  const res = await coletarEstacoes(tarefas, {
    concorrencia: 2,
    timeoutMs: 100,
    maxTentativas: 3,
    backoffBaseMs: 50,
    relogio,
    sinal: ac.signal,
  });
  assert.equal(chamadas, 0);
  assert.ok(res.every((r) => !r.ok && r.erro instanceof ErroAbortado && r.tentativas === 0));
});

test("abort durante execucao e backoff cancela timers e impede tarefas na fila", async () => {
  const relogio = new RelogioFalso();
  const ac = new AbortController();
  let iniciadas = 0;

  const tarefas: TarefaEstacao<string>[] = [
    {
      id: "E1",
      executar: async () => {
        iniciadas += 1;
        throw new Error("falha transitória");
      },
    },
    {
      id: "E2",
      executar: () => {
        iniciadas += 1;
        return new Promise(() => {}); // nunca resolve
      },
    },
    {
      id: "E3",
      executar: async () => {
        iniciadas += 1;
        return "nao deve iniciar";
      },
    },
  ];

  const prom = coletarEstacoes(tarefas, {
    concorrencia: 2,
    timeoutMs: 1000,
    maxTentativas: 3,
    backoffBaseMs: 500,
    relogio,
    sinal: ac.signal,
  });

  // E1 está dormindo no backoff (500ms), E2 está esperando timeout (1000ms), E3 está na fila
  await relogio.avancar(100);
  ac.abort();

  const res = await prom;
  assert.equal(iniciadas, 2);
  assert.equal(res[0].ok, false);
  assert.equal(res[0].tentativas, 1);
  assert.equal(res[1].ok, false);
  assert.equal(res[1].tentativas, 1);
  assert.equal(res[2].ok, false);
  assert.equal(res[2].tentativas, 0);
  assert.ok(res.every((r) => !r.ok && r.erro instanceof ErroAbortado));
  assert.equal(relogio.ativos(), 0);
});

test("lista vazia retorna array vazio e erros nao-Error sao normalizados", async () => {
  const relogio = new RelogioFalso();
  assert.deepEqual(
    await coletarEstacoes([], { concorrencia: 2, timeoutMs: 100, maxTentativas: 1, backoffBaseMs: 0, relogio }),
    [],
  );
  const [r] = await coletarEstacoes(
    [{ id: "S1", executar: async () => { throw "erro-string"; } }],
    { concorrencia: 1, timeoutMs: 100, maxTentativas: 1, backoffBaseMs: 0, relogio },
  );
  assert.equal(r.ok, false);
  if (!r.ok) {
    assert.ok(r.erro instanceof Error);
    assert.equal(r.erro.message, "erro-string");
  }
});

test("validacoes de opcoes invalidas rejeitam com erro", async () => {
  const base = { concorrencia: 1, timeoutMs: 100, maxTentativas: 1, backoffBaseMs: 0 };
  await assert.rejects(() => coletarEstacoes([], { ...base, concorrencia: 0 }));
  await assert.rejects(() => coletarEstacoes([], { ...base, concorrencia: 1.5 }));
  await assert.rejects(() => coletarEstacoes([], { ...base, timeoutMs: 0 }));
  await assert.rejects(() => coletarEstacoes([], { ...base, maxTentativas: 0 }));
  await assert.rejects(() => coletarEstacoes([], { ...base, backoffBaseMs: -1 }));
});
