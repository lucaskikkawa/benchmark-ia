export interface Relogio {
  agora(): number;
  agendar(ms: number, fn: () => void): () => void;
}

export interface TarefaEstacao<T> {
  id: string;
  executar: (tentativa: number, sinal?: AbortSignal) => Promise<T>;
}

export interface OpcoesColeta {
  concorrencia: number;
  timeoutMs: number;
  maxTentativas: number;
  backoffBaseMs: number;
  relogio?: Relogio;
  deveRetentar?: (erro: unknown) => boolean;
  sinal?: AbortSignal;
}

export type ResultadoEstacao<T> =
  | { id: string; ok: true; valor: T; tentativas: number }
  | { id: string; ok: false; erro: Error; tentativas: number };

export class ErroTimeout extends Error {
  constructor(mensagem = "Tempo limite excedido") {
    super(mensagem);
    this.name = "ErroTimeout";
  }
}

export class ErroAbortado extends Error {
  constructor(mensagem = "Operação abortada") {
    super(mensagem);
    this.name = "ErroAbortado";
  }
}

const RELOGIO_PADRAO: Relogio = {
  agora: () => Date.now(),
  agendar: (ms: number, fn: () => void) => {
    const handle = setTimeout(fn, ms);
    return () => clearTimeout(handle);
  },
};

function normalizarErro(erro: unknown): Error {
  return erro instanceof Error ? erro : new Error(String(erro));
}

function esperarComAbort(ms: number, relogio: Relogio, sinal?: AbortSignal): Promise<void> {
  if (sinal?.aborted) {
    return Promise.reject(new ErroAbortado());
  }
  if (ms <= 0) {
    return Promise.resolve();
  }
  return new Promise<void>((resolve, reject) => {
    let finalizado = false;
    let cancelarTimer: (() => void) | null = null;

    const onAbort = () => {
      if (finalizado) return;
      finalizado = true;
      cancelarTimer?.();
      reject(new ErroAbortado());
    };

    sinal?.addEventListener("abort", onAbort, { once: true });
    cancelarTimer = relogio.agendar(ms, () => {
      if (finalizado) return;
      finalizado = true;
      sinal?.removeEventListener("abort", onAbort);
      resolve();
    });
  });
}

function executarTentativa<T>(
  tarefa: TarefaEstacao<T>,
  tentativa: number,
  timeoutMs: number,
  relogio: Relogio,
  sinal?: AbortSignal,
): Promise<T> {
  if (sinal?.aborted) {
    return Promise.reject(new ErroAbortado());
  }

  return new Promise<T>((resolve, reject) => {
    let liquidado = false;
    let cancelarTimer: (() => void) | null = null;

    const limpar = () => {
      cancelarTimer?.();
      cancelarTimer = null;
      sinal?.removeEventListener("abort", onAbort);
    };

    const onAbort = () => {
      if (liquidado) return;
      liquidado = true;
      limpar();
      reject(new ErroAbortado());
    };

    sinal?.addEventListener("abort", onAbort, { once: true });

    cancelarTimer = relogio.agendar(timeoutMs, () => {
      if (liquidado) return;
      liquidado = true;
      limpar();
      reject(new ErroTimeout(`Timeout na estação ${tarefa.id} após ${timeoutMs}ms`));
    });

    let promessa: Promise<T>;
    try {
      promessa = Promise.resolve(tarefa.executar(tentativa, sinal));
    } catch (erroSincrono) {
      if (!liquidado) {
        liquidado = true;
        limpar();
        reject(normalizarErro(erroSincrono));
      }
      return;
    }

    promessa.then(
      (valor) => {
        if (liquidado) return;
        liquidado = true;
        limpar();
        resolve(valor);
      },
      (erro) => {
        if (liquidado) return;
        liquidado = true;
        limpar();
        reject(normalizarErro(erro));
      },
    );
  });
}

async function processarTarefa<T>(
  tarefa: TarefaEstacao<T>,
  opcoes: OpcoesColeta,
  relogio: Relogio,
): Promise<ResultadoEstacao<T>> {
  const { timeoutMs, maxTentativas, backoffBaseMs, sinal } = opcoes;
  const deveRetentar = opcoes.deveRetentar ?? (() => true);

  if (sinal?.aborted) {
    return { id: tarefa.id, ok: false, erro: new ErroAbortado(), tentativas: 0 };
  }

  let tentativa = 0;
  while (tentativa < maxTentativas) {
    if (sinal?.aborted) {
      return { id: tarefa.id, ok: false, erro: new ErroAbortado(), tentativas: tentativa };
    }
    tentativa += 1;
    try {
      const valor = await executarTentativa(tarefa, tentativa, timeoutMs, relogio, sinal);
      return { id: tarefa.id, ok: true, valor, tentativas: tentativa };
    } catch (erroBruto) {
      const erro = normalizarErro(erroBruto);
      if (erro instanceof ErroAbortado || sinal?.aborted) {
        return { id: tarefa.id, ok: false, erro: new ErroAbortado(), tentativas: tentativa };
      }
      const podeTentarNovamente = tentativa < maxTentativas && deveRetentar(erro);
      if (!podeTentarNovamente) {
        return { id: tarefa.id, ok: false, erro, tentativas: tentativa };
      }
      const delay = backoffBaseMs * (2 ** (tentativa - 1));
      try {
        await esperarComAbort(delay, relogio, sinal);
      } catch {
        return { id: tarefa.id, ok: false, erro: new ErroAbortado(), tentativas: tentativa };
      }
    }
  }

  return { id: tarefa.id, ok: false, erro: new Error("Falha inesperada"), tentativas: tentativa };
}

export async function coletarEstacoes<T>(
  tarefas: TarefaEstacao<T>[],
  opcoes: OpcoesColeta,
): Promise<ResultadoEstacao<T>[]> {
  if (!Number.isInteger(opcoes.concorrencia) || opcoes.concorrencia < 1) {
    throw new RangeError("concorrencia deve ser inteiro >= 1");
  }
  if (typeof opcoes.timeoutMs !== "number" || !Number.isFinite(opcoes.timeoutMs) || opcoes.timeoutMs <= 0) {
    throw new RangeError("timeoutMs deve ser número finito > 0");
  }
  if (!Number.isInteger(opcoes.maxTentativas) || opcoes.maxTentativas < 1) {
    throw new RangeError("maxTentativas deve ser inteiro >= 1");
  }
  if (
    typeof opcoes.backoffBaseMs !== "number" ||
    !Number.isFinite(opcoes.backoffBaseMs) ||
    opcoes.backoffBaseMs < 0
  ) {
    throw new RangeError("backoffBaseMs deve ser número finito >= 0");
  }

  if (tarefas.length === 0) {
    return [];
  }

  const relogio = opcoes.relogio ?? RELOGIO_PADRAO;
  const resultados: ResultadoEstacao<T>[] = new Array(tarefas.length);
  let proximoIndice = 0;

  const numWorkers = Math.min(opcoes.concorrencia, tarefas.length);
  const workers: Promise<void>[] = [];

  for (let w = 0; w < numWorkers; w += 1) {
    workers.push(
      (async () => {
        while (proximoIndice < tarefas.length) {
          const idx = proximoIndice;
          proximoIndice += 1;
          resultados[idx] = await processarTarefa(tarefas[idx], opcoes, relogio);
        }
      })(),
    );
  }

  await Promise.all(workers);
  return resultados;
}
