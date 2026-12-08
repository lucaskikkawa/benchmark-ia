// Marcas de atletismo: tempos (centésimos) e distâncias (centímetros) <-> texto.

const SEM_MARCA = new Set(["DNF", "DNS", "DQ"]);
const FORMATO = /^(?:(\d{1,2}):([0-5]\d)|(\d{1,2}))\.(\d{2})$/;
const FORMATO_CAMPO = /^(\d{1,2})\.(\d{2})$/;

/** Provas de campo (maior marca vence): nome começa com "salto" ou "arremesso". */
export const ehCampo = (prova: string): boolean => prova.startsWith("salto") || prova.startsWith("arremesso");

/** Distância em centímetros ("M.cc"); null para DNF/DNS/DQ; Error para formato inválido. */
export function centimetros(marca: string): number | null {
  const texto = marca.trim();
  if (SEM_MARCA.has(texto)) return null;
  const m = FORMATO_CAMPO.exec(texto);
  if (!m) throw new Error(`marca de campo inválida: ${JSON.stringify(marca)}`);
  return Number(m[1]) * 100 + Number(m[2]);
}

export const formatarCampo = (total: number): string => `${Math.floor(total / 100)}.${String(total % 100).padStart(2, "0")}`;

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

/** Valor da marca conforme o tipo da prova (centímetros no campo, centésimos nas demais). */
export function lerMarca(prova: string, marca: string): number | null {
  return ehCampo(prova) ? centimetros(marca) : centesimos(marca);
}

/** Texto da marca conforme o tipo da prova ("85.30" no campo; formatarMarca nas demais). */
export function formatarPara(prova: string, valor: number): string {
  return ehCampo(prova) ? formatarCampo(valor) : formatarMarca(valor);
}
