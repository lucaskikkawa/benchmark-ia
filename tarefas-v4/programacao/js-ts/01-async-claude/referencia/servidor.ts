// API HTTP do painel: GET /previsoes?paradas=A,B,C e GET /saude.
import http from "node:http";
import { CachePrevisoes } from "./cache.ts";
import { montarPainel } from "./painel.ts";
import { consultarPrevisoes } from "./previsoes.ts";
import type { Buscar, Opcoes, Resultado } from "./previsoes.ts";

export const MAX_PARADAS = 20;

export interface OpcoesServidor extends Omit<Opcoes, "sinal"> {
  buscar: Buscar;
  cacheMs: number;
  agora?: () => number;
}

function responder(res: http.ServerResponse, status: number, corpo: unknown): void {
  res.writeHead(status, { "content-type": "application/json; charset=utf-8" });
  res.end(JSON.stringify(corpo));
}

// Consulta só as paradas sem previsão válida no cache; guarda as novas bem-sucedidas.
export async function previsoesComCache(paradas: string[], cache: CachePrevisoes,
                                        op: OpcoesServidor): Promise<Resultado[]> {
  const doCache = new Map<number, number>();
  const pendentes: string[] = [];
  paradas.forEach((p, i) => {
    const m = p.trim() === "" ? undefined : cache.obter(p);
    if (m === undefined) pendentes.push(p);
    else doCache.set(i, m);
  });
  const { buscar, cacheMs: _c, agora: _a, ...opcoes } = op;
  const novos = await consultarPrevisoes(pendentes, buscar, opcoes);
  for (const r of novos) if (r.ok) cache.guardar(r.parada, r.minutos);
  let k = 0;
  return paradas.map((parada, i) => (doCache.has(i) ? { parada, ok: true, minutos: doCache.get(i)! } : novos[k++]));
}

export function criarServidor(op: OpcoesServidor): http.Server {
  const cache = new CachePrevisoes(op.cacheMs, op.agora);
  return http.createServer(async (req, res) => {
    const url = new URL(req.url ?? "/", "http://localhost");
    if (url.pathname !== "/previsoes" && url.pathname !== "/saude") return responder(res, 404, { erro: "rota inexistente" });
    if (req.method !== "GET") return responder(res, 405, { erro: "método não permitido" });
    if (url.pathname === "/saude") return responder(res, 200, { ok: true });
    const bruto = url.searchParams.get("paradas");
    if (bruto === null || bruto.trim() === "") return responder(res, 400, { erro: "informe paradas" });
    const paradas = bruto.split(",");
    if (paradas.length > MAX_PARADAS) return responder(res, 400, { erro: `no máximo ${MAX_PARADAS} paradas` });
    try {
      responder(res, 200, montarPainel(await previsoesComCache(paradas, cache, op)));
    } catch (e) {
      responder(res, 500, { erro: e instanceof Error ? e.message : String(e) });
    }
  });
}
