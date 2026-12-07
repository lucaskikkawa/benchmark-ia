// Relatório final do torneio: leitura -> classificação por prova -> medalhas, pontos e recordes.
import { readFile } from "node:fs/promises";
import { melhoresMarcas, pontuacaoPorClube, quadroDeMedalhas } from "./classificacao.ts";
import type { Medalhas, Melhor, Pontuacao } from "./classificacao.ts";
import { lerCsv } from "./leitura.ts";
import { ehCampo, lerMarca } from "./marcas.ts";

export interface Relatorio {
  provas: Record<string, Melhor[]>;
  medalhas: Medalhas[];
  pontuacao: Pontuacao[];
  recordes: { prova: string; atleta: string; marca: string }[];
}

/** Recorde batido = melhor marca da prova estritamente melhor que a de `recordes[prova]`. */
export function gerarRelatorio(textoCsv: string, recordes: Record<string, string> = {}): Relatorio {
  const registros = lerCsv(textoCsv);
  const nomes = [...new Set(registros.map((r) => r.prova))].sort((a, b) => (a < b ? -1 : a > b ? 1 : 0));
  const provas: Record<string, Melhor[]> = {};
  const batidos: Relatorio["recordes"] = [];
  for (const prova of nomes) {
    provas[prova] = melhoresMarcas(registros, prova);
    const recorde = recordes[prova];
    const lider = provas[prova][0];
    if (recorde === undefined || lider === undefined) continue;
    const atual = lerMarca(prova, recorde);
    const novo = lerMarca(prova, lider.marca)!;
    const melhor = atual === null || (ehCampo(prova) ? novo > atual : novo < atual);
    if (melhor) batidos.push({ prova, atleta: lider.atleta, marca: lider.marca });
  }
  return { provas, medalhas: quadroDeMedalhas(registros), pontuacao: pontuacaoPorClube(registros), recordes: batidos };
}

/** Lê os arquivos e devolve {codigo, saida}: 0 e o JSON do relatório; 2 e a mensagem de erro. */
export async function executar(caminhoCsv: string, caminhoRecordes?: string): Promise<{ codigo: number; saida: string }> {
  try {
    const texto = await readFile(caminhoCsv, "utf8");
    let recordes: Record<string, string> = {};
    if (caminhoRecordes !== undefined) {
      const dados: unknown = JSON.parse(await readFile(caminhoRecordes, "utf8"));
      if (typeof dados !== "object" || dados === null || Array.isArray(dados)
          || !Object.values(dados).every((v) => typeof v === "string")) {
        throw new Error("recordes devem ser um objeto {prova: marca}");
      }
      recordes = dados as Record<string, string>;
    }
    return { codigo: 0, saida: JSON.stringify(gerarRelatorio(texto, recordes)) };
  } catch (e) {
    return { codigo: 2, saida: `erro: ${(e as Error).message}` };
  }
}
