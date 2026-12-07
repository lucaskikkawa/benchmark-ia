// Consulta de previsões de chegada com concorrência limitada, retry com backoff e timeout.

export interface Relogio {
  dormir(ms: number): Promise<void>;
}

export type Erro = "timeout" | "falha" | "inexistente" | "cancelada";

export type Resultado =
  | { parada: string; ok: true; minutos: number }
  | { parada: string; ok: false; erro: Erro };

export interface Opcoes {
  concorrencia: number;
  tentativas: number;
  timeoutMs: number;
  esperaBaseMs: number;
  esperaMaxMs?: number;
  relogio?: Relogio;
  sinal?: AbortSignal;
}

export type Buscar = (parada: string, sinal: AbortSignal) => Promise<number>;
type Tentativa = { ok: true; minutos: number } | { ok: false; erro: Erro };

const relogioReal: Relogio = {
  dormir: (ms) => new Promise((resolve) => setTimeout(resolve, ms)),
};

const TIMEOUT = Symbol("timeout");

function classificarErro(e: unknown): Tentativa {
  const nome = typeof e === "object" && e !== null ? (e as { name?: unknown }).name : undefined;
  return { ok: false, erro: nome === "NaoEncontrado" ? "inexistente" : "falha" };
}

function minutosValidos(valor: unknown): valor is number {
  return typeof valor === "number" && Number.isFinite(valor) && valor >= 0;
}

const CANCELADO = Symbol("cancelado");

// Promessa que resolve (com CANCELADO) quando o sinal global for abortado; nunca, sem sinal.
function quandoCancelar(sinal: AbortSignal | undefined): Promise<typeof CANCELADO> {
  return new Promise((resolve) => {
    if (!sinal) return;
    if (sinal.aborted) return resolve(CANCELADO);
    sinal.addEventListener("abort", () => resolve(CANCELADO), { once: true });
  });
}

async function tentar(parada: string, buscar: Buscar, timeoutMs: number, relogio: Relogio,
                      cancelado: Promise<typeof CANCELADO>): Promise<Tentativa> {
  const controle = new AbortController();
  let chamada: Promise<number>;
  try {
    chamada = Promise.resolve(buscar(parada, controle.signal));
  } catch (e) {
    return classificarErro(e);
  }
  chamada.catch(() => {}); // resposta tardia (pós-timeout) não pode virar rejeição não tratada
  try {
    const vencedor = await Promise.race([chamada, relogio.dormir(timeoutMs).then(() => TIMEOUT), cancelado]);
    if (vencedor === TIMEOUT || vencedor === CANCELADO) {
      controle.abort();
      return { ok: false, erro: vencedor === TIMEOUT ? "timeout" : "cancelada" };
    }
    // valor que não é número finito >= 0 conta como falha comum (pode tentar de novo)
    return minutosValidos(vencedor) ? { ok: true, minutos: vencedor } : { ok: false, erro: "falha" };
  } catch (e) {
    return classificarErro(e);
  }
}

async function consultarParada(chave: string, buscar: Buscar, opcoes: Opcoes, relogio: Relogio,
                               cancelado: Promise<typeof CANCELADO>): Promise<Tentativa> {
  if (chave === "") return { ok: false, erro: "inexistente" };
  let ultima: Tentativa = { ok: false, erro: "falha" };
  for (let k = 1; k <= opcoes.tentativas; k++) {
    if (opcoes.sinal?.aborted) return { ok: false, erro: "cancelada" };
    ultima = await tentar(chave, buscar, opcoes.timeoutMs, relogio, cancelado);
    // inexistente não adianta repetir; cancelada encerra na hora
    if (ultima.ok || ultima.erro === "inexistente" || ultima.erro === "cancelada") break;
    if (k < opcoes.tentativas) {
      const espera = Math.min(opcoes.esperaBaseMs * 2 ** (k - 1), opcoes.esperaMaxMs ?? Infinity);
      if ((await Promise.race([relogio.dormir(espera), cancelado])) === CANCELADO) {
        return { ok: false, erro: "cancelada" };
      }
    }
  }
  return ultima;
}

function validarTempos({ timeoutMs, esperaBaseMs, esperaMaxMs }: Opcoes): void {
  if (typeof timeoutMs !== "number" || !Number.isFinite(timeoutMs) || timeoutMs <= 0) {
    throw new RangeError("timeoutMs deve ser número finito > 0");
  }
  if (typeof esperaBaseMs !== "number" || !Number.isFinite(esperaBaseMs) || esperaBaseMs < 0) {
    throw new RangeError("esperaBaseMs deve ser número finito >= 0");
  }
  if (esperaMaxMs !== undefined && (typeof esperaMaxMs !== "number" || Number.isNaN(esperaMaxMs) || esperaMaxMs < 0)) {
    throw new RangeError("esperaMaxMs deve ser número >= 0");
  }
}

export async function consultarPrevisoes(paradas: string[], buscar: Buscar, opcoes: Opcoes): Promise<Resultado[]> {
  const { concorrencia, tentativas } = opcoes;
  if (!Number.isInteger(concorrencia) || concorrencia < 1) throw new RangeError("concorrencia deve ser inteiro >= 1");
  if (!Number.isInteger(tentativas) || tentativas < 1) throw new RangeError("tentativas deve ser inteiro >= 1");
  validarTempos(opcoes);
  const relogio = opcoes.relogio ?? relogioReal;
  const cancelado = quandoCancelar(opcoes.sinal);
  // Paradas comparadas sem espaços nas pontas: repetidas compartilham uma única consulta (ordem
  // das primeiras ocorrências); vazias são inexistentes sem consulta nem vaga.
  const distintas = [...new Set(paradas.map((p) => p.trim()))].filter((p) => p !== "");
  const porChave = new Map<string, Tentativa>([["", { ok: false, erro: "inexistente" }]]);
  let proxima = 0;
  // Cada "trabalhador" pega a próxima parada distinta livre até acabar a lista.
  async function trabalhador(): Promise<void> {
    while (proxima < distintas.length) {
      const chave = distintas[proxima++];
      porChave.set(chave, await consultarParada(chave, buscar, opcoes, relogio, cancelado));
    }
  }
  await Promise.all(Array.from({ length: Math.min(concorrencia, distintas.length) }, trabalhador));
  return paradas.map((parada) => ({ parada, ...porChave.get(parada.trim())! }) as Resultado);
}
