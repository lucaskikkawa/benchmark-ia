// Painel de chegadas: transforma os resultados das consultas em itens ordenados para exibição.
import type { Resultado } from "./previsoes.ts";

export interface ItemPainel {
  parada: string;          // texto da parada sem espaços nas pontas
  texto: string;           // "agora", "1 min", "7 min" ou a mensagem de erro
  minutos: number | null;  // minutos inteiros (arredondados para cima) ou null em erro
}

export interface Painel {
  itens: ItemPainel[];
  disponiveis: number;     // quantos itens têm previsão
  proxima: string | null;  // parada com a menor previsão (null se nenhuma)
}

const MENSAGENS = {
  timeout: "sem resposta",
  falha: "indisponível",
  inexistente: "parada inexistente",
  cancelada: "cancelada",
} as const;

export function textoDe(r: Resultado): string {
  if (!r.ok) return MENSAGENS[r.erro];
  const minutos = Math.ceil(r.minutos);
  return minutos === 0 ? "agora" : `${minutos} min`;
}

// Itens com previsão primeiro, por minutos crescentes (empate: ordem original); depois os com
// erro, na ordem original.
export function montarPainel(resultados: Resultado[]): Painel {
  const itens = resultados.map((r, indice) => ({
    indice,
    item: { parada: r.parada.trim(), texto: textoDe(r), minutos: r.ok ? Math.ceil(r.minutos) : null },
  }));
  const chave = (m: number | null) => (m === null ? Infinity : m);
  itens.sort((a, b) => chave(a.item.minutos) - chave(b.item.minutos) || a.indice - b.indice);
  const ordenados = itens.map((x) => x.item);
  const disponiveis = ordenados.filter((i) => i.minutos !== null).length;
  return { itens: ordenados, disponiveis, proxima: disponiveis > 0 ? ordenados[0].parada : null };
}
