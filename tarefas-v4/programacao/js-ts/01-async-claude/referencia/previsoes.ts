// Consulta de previsões de chegada com concorrência limitada, retry com backoff e timeout.

export interface Relogio {
  dormir(ms: number): Promise<void>;
}

export type Resultado =
  | { parada: string; ok: true; minutos: number }
  | { parada: string; ok: false; erro: "timeout" | "falha" };

export interface Opcoes {
  concorrencia: number;
  tentativas: number;
  timeoutMs: number;
  esperaBaseMs: number;
  relogio?: Relogio;
}

type Buscar = (parada: string, sinal: AbortSignal) => Promise<number>;
type Tentativa = { ok: true; minutos: number } | { ok: false; erro: "timeout" | "falha" };

const relogioReal: Relogio = {
  dormir: (ms) => new Promise((resolve) => setTimeout(resolve, ms)),
};

const TIMEOUT = Symbol("timeout");

async function tentar(parada: string, buscar: Buscar, timeoutMs: number, relogio: Relogio): Promise<Tentativa> {
  const controle = new AbortController();
  let chamada: Promise<number>;
  try {
    chamada = Promise.resolve(buscar(parada, controle.signal));
  } catch {
    return { ok: false, erro: "falha" };
  }
  chamada.catch(() => {}); // resposta tardia (pós-timeout) não pode virar rejeição não tratada
  try {
    const vencedor = await Promise.race([chamada, relogio.dormir(timeoutMs).then(() => TIMEOUT)]);
    if (vencedor === TIMEOUT) {
      controle.abort();
      return { ok: false, erro: "timeout" };
    }
    return { ok: true, minutos: vencedor };
  } catch {
    return { ok: false, erro: "falha" };
  }
}

async function consultarParada(parada: string, buscar: Buscar, opcoes: Opcoes, relogio: Relogio): Promise<Resultado> {
  let ultima: Tentativa = { ok: false, erro: "falha" };
  for (let k = 1; k <= opcoes.tentativas; k++) {
    ultima = await tentar(parada, buscar, opcoes.timeoutMs, relogio);
    if (ultima.ok) break;
    if (k < opcoes.tentativas) await relogio.dormir(opcoes.esperaBaseMs * 2 ** (k - 1));
  }
  return { parada, ...ultima };
}

export async function consultarPrevisoes(paradas: string[], buscar: Buscar, opcoes: Opcoes): Promise<Resultado[]> {
  const { concorrencia, tentativas } = opcoes;
  if (!Number.isInteger(concorrencia) || concorrencia < 1) throw new RangeError("concorrencia deve ser inteiro >= 1");
  if (!Number.isInteger(tentativas) || tentativas < 1) throw new RangeError("tentativas deve ser inteiro >= 1");
  const relogio = opcoes.relogio ?? relogioReal;
  const resultados: Resultado[] = new Array(paradas.length);
  let proxima = 0;
  // Cada "trabalhador" pega a próxima parada livre até acabar a lista.
  async function trabalhador(): Promise<void> {
    while (proxima < paradas.length) {
      const i = proxima++;
      resultados[i] = await consultarParada(paradas[i], buscar, opcoes, relogio);
    }
  }
  await Promise.all(Array.from({ length: Math.min(concorrencia, paradas.length) }, trabalhador));
  return resultados;
}
