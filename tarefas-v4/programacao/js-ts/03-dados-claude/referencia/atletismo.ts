// Resultados de atletismo: conversão de marcas, melhores marcas por prova e quadro de medalhas.

export interface Registro {
  atleta: string;
  clube: string;
  prova: string;
  marca: string;
}

export interface Melhor {
  atleta: string;
  clube: string;
  marca: string;
}

export interface Medalhas {
  clube: string;
  ouro: number;
  prata: number;
  bronze: number;
}

const SEM_MARCA = new Set(["DNF", "DNS", "DQ"]);
const FORMATO = /^(?:(\d{1,2}):([0-5]\d)|(\d{1,2}))\.(\d{2})$/;

/** Tempo em centésimos; null para DNF/DNS/DQ; Error para formato inválido. */
export function centesimos(marca: string): number | null {
  const texto = marca.trim();
  if (SEM_MARCA.has(texto)) return null;
  const m = FORMATO.exec(texto);
  if (!m) throw new Error(`marca inválida: ${JSON.stringify(marca)}`);
  const [, minutos, segundosComMinuto, segundosSozinhos, cc] = m;
  const segundos = minutos !== undefined ? Number(minutos) * 60 + Number(segundosComMinuto) : Number(segundosSozinhos);
  return segundos * 100 + Number(cc);
}

export function formatarMarca(total: number): string {
  const cc = String(total % 100).padStart(2, "0");
  const segundos = Math.floor(total / 100);
  if (segundos < 60) return `${segundos}.${cc}`;
  return `${Math.floor(segundos / 60)}:${String(segundos % 60).padStart(2, "0")}.${cc}`;
}

const normalizarNome = (nome: string): string => nome.trim().replace(/\s+/g, " ");
const comparar = (a: string, b: string): number => (a < b ? -1 : a > b ? 1 : 0);

function melhoresEmCentesimos(registros: Registro[], prova: string) {
  const melhores = new Map<string, { atleta: string; clube: string; tempo: number }>();
  for (const r of registros) {
    if (r.prova !== prova) continue;
    const tempo = centesimos(r.marca);
    if (tempo === null) continue;
    const atleta = normalizarNome(r.atleta);
    const atual = melhores.get(atleta);
    if (!atual || tempo < atual.tempo) melhores.set(atleta, { atleta, clube: r.clube, tempo });
  }
  return [...melhores.values()].sort((a, b) => a.tempo - b.tempo || comparar(a.atleta, b.atleta));
}

export function melhoresMarcas(registros: Registro[], prova: string): Melhor[] {
  return melhoresEmCentesimos(registros, prova).map(({ atleta, clube, tempo }) => ({ atleta, clube, marca: formatarMarca(tempo) }));
}

export function quadroDeMedalhas(registros: Registro[]): Medalhas[] {
  const quadro = new Map<string, Medalhas>();
  const tipos = ["ouro", "prata", "bronze"] as const;
  for (const prova of new Set(registros.map((r) => r.prova))) {
    const lista = melhoresEmCentesimos(registros, prova);
    let posicao = 0;
    lista.forEach((item, i) => {
      if (i === 0 || item.tempo !== lista[i - 1].tempo) posicao = i + 1; // empate divide a posição
      if (posicao > 3) return;
      const linha = quadro.get(item.clube) ?? { clube: item.clube, ouro: 0, prata: 0, bronze: 0 };
      linha[tipos[posicao - 1]]++;
      quadro.set(item.clube, linha);
    });
  }
  return [...quadro.values()].sort(
    (a, b) => b.ouro - a.ouro || b.prata - a.prata || b.bronze - a.bronze || comparar(a.clube, b.clube),
  );
}
