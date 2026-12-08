// Classificação: melhores marcas por prova, quadro de medalhas e pontuação por clube.
import { ehCampo, formatarPara, lerMarca } from "./marcas.ts";

export interface Registro {
  atleta: string;
  clube: string;
  prova: string;
  marca: string;
  vento?: number;
}

export interface Melhor {
  atleta: string;
  clube: string;
  marca: string;
}

export interface Pontuacao {
  clube: string;
  pontos: string;
}

export interface Medalhas {
  clube: string;
  ouro: number;
  prata: number;
  bronze: number;
}

const VENTO_MAXIMO = 2.0;

const normalizarNome = (nome: string): string => nome.trim().replace(/\s+/g, " ");
const chaveClube = (clube: string): string => normalizarNome(clube).toLowerCase();

/** Grafia (normalizada) da primeira ocorrência de cada clube em todos os registros. */
function grafiasDosClubes(registros: Registro[]): Map<string, string> {
  const grafias = new Map<string, string>();
  for (const r of registros) {
    if (!grafias.has(chaveClube(r.clube))) grafias.set(chaveClube(r.clube), normalizarNome(r.clube));
  }
  return grafias;
}
const comparar = (a: string, b: string): number => (a < b ? -1 : a > b ? 1 : 0);

/** Melhor marca (valor inteiro) por atleta, já ordenada da melhor para a pior. */
function melhoresEmCentesimos(registros: Registro[], prova: string) {
  const campo = ehCampo(prova);
  const daProva = registros.filter((r) => r.prova === prova);
  const valores = daProva.map((r) => lerMarca(prova, r.marca)); // valida tudo antes (inválida lança)
  // DQ em qualquer registro tira o atleta da prova
  const desclassificados = new Set(daProva.filter((r) => r.marca.trim() === "DQ").map((r) => normalizarNome(r.atleta)));
  const melhores = new Map<string, { atleta: string; clube: string; tempo: number }>();
  daProva.forEach((r, i) => {
    const tempo = valores[i];
    const atleta = normalizarNome(r.atleta);
    if (tempo === null || desclassificados.has(atleta)) return;
    if (r.vento !== undefined && r.vento > VENTO_MAXIMO) return; // marca com vento a favor acima do limite
    const atual = melhores.get(atleta);
    // estritamente melhor: em empate do mesmo atleta fica o primeiro registro
    if (!atual || (campo ? tempo > atual.tempo : tempo < atual.tempo)) melhores.set(atleta, { atleta, clube: r.clube, tempo });
  });
  const sinal = campo ? -1 : 1;
  const grafias = grafiasDosClubes(registros);
  return [...melhores.values()]
    .map((m) => ({ ...m, clube: grafias.get(chaveClube(m.clube))! }))
    .sort((a, b) => sinal * (a.tempo - b.tempo) || comparar(a.atleta, b.atleta));
}

type Classificado = ReturnType<typeof melhoresEmCentesimos>[number];

/** Grupos de empatados, cada um com a posição inicial (1, 1, 3, ...). */
function gruposComPosicao(lista: Classificado[]): { posicao: number; membros: Classificado[] }[] {
  const grupos: { posicao: number; membros: Classificado[] }[] = [];
  lista.forEach((item, i) => {
    if (i > 0 && item.tempo === lista[i - 1].tempo) grupos[grupos.length - 1].membros.push(item);
    else grupos.push({ posicao: i + 1, membros: [item] });
  });
  return grupos;
}

export function melhoresMarcas(registros: Registro[], prova: string): Melhor[] {
  return melhoresEmCentesimos(registros, prova).map(({ atleta, clube, tempo }) => ({ atleta, clube, marca: formatarPara(prova, tempo) }));
}

export function quadroDeMedalhas(registros: Registro[]): Medalhas[] {
  const quadro = new Map<string, Medalhas>();
  const tipos = ["ouro", "prata", "bronze"] as const;
  for (const prova of new Set(registros.map((r) => r.prova))) {
    // empate divide a posição; a seguinte é pulada
    for (const { posicao, membros } of gruposComPosicao(melhoresEmCentesimos(registros, prova))) {
      if (posicao > 3) continue;
      for (const item of membros) {
        const linha = quadro.get(item.clube) ?? { clube: item.clube, ouro: 0, prata: 0, bronze: 0 };
        linha[tipos[posicao - 1]]++;
        quadro.set(item.clube, linha);
      }
    }
  }
  return [...quadro.values()].sort(
    (a, b) => b.ouro - a.ouro || b.prata - a.prata || b.bronze - a.bronze || comparar(a.clube, b.clube),
  );
}

/** Pontos de uma posição: 1º = 8, 2º = 7, ..., 8º = 1, depois 0. */
const pontosDaPosicao = (posicao: number): number => Math.max(0, 9 - posicao);

export function pontuacaoPorClube(registros: Registro[]): Pontuacao[] {
  const total = new Map<string, number>(); // em centésimos de ponto (inteiro, sem erro de float)
  for (const prova of new Set(registros.map((r) => r.prova))) {
    for (const { posicao, membros } of gruposComPosicao(melhoresEmCentesimos(registros, prova))) {
      let soma = 0;
      for (let p = posicao; p < posicao + membros.length; p++) soma += pontosDaPosicao(p);
      // cada empatado recebe soma/k arredondado a 2 casas, meio para cima, ANTES de somar ao clube
      const cada = Math.round((soma * 100) / membros.length);
      for (const item of membros) total.set(item.clube, (total.get(item.clube) ?? 0) + cada);
    }
  }
  return [...total.entries()]
    .filter(([, c]) => c > 0)
    .sort((a, b) => b[1] - a[1] || comparar(a[0], b[0]))
    .map(([clube, c]) => ({ clube, pontos: `${Math.floor(c / 100)}.${String(c % 100).padStart(2, "0")}` }));
}
