export type CodigoErro = "VALIDACAO" | "NAO_ENCONTRADO" | "CONFLITO" | "PRECONDICAO" | "REGRA_NEGOCIO";

export class ErroDominio extends Error {
  readonly codigo: CodigoErro;
  constructor(codigo: CodigoErro, mensagem: string) {
    super(mensagem);
    this.name = "ErroDominio";
    this.codigo = codigo;
  }
}

export type LoteEntrada = { codigo: string; codigo_chave: string; vacina: string; doses_totais: number; validade: string };
export type AgendamentoEntrada = { cpf: string; paciente: string; codigo_lote: string; codigo_lote_chave: string; data: string };
export type PatchEntrada = { data?: string; codigo_lote?: string; codigo_lote_chave?: string };
export type FiltroLotes = { vacina?: string; disponiveis?: boolean };

const DATA_RE = /^(\d{4})-(\d{2})-(\d{2})$/;
const IF_MATCH_RE = /^"v([1-9]\d*)"$/;
const diasNoMes = (a: number, m: number): number =>
  m === 2 ? ((a % 4 === 0 && a % 100 !== 0) || a % 400 === 0 ? 29 : 28) : [4, 6, 9, 11].includes(m) ? 30 : 31;

function exigirObjeto(v: unknown): Record<string, unknown> {
  if (v === null || typeof v !== "object" || Array.isArray(v)) throw new ErroDominio("VALIDACAO", "Corpo deve ser um objeto");
  return v as Record<string, unknown>;
}

export function normalizarTexto(valor: unknown): string {
  const limpo = typeof valor === "string" ? valor.normalize("NFC").trim().replace(/\s+/g, " ") : "";
  if (!limpo) throw new ErroDominio("VALIDACAO", "Texto obrigatório inválido");
  return limpo;
}

export function normalizarCpf(valor: unknown): string {
  const limpo = typeof valor === "string" ? valor.replace(/[.-]/g, "") : "";
  if (!/^\d{11}$/.test(limpo)) throw new ErroDominio("VALIDACAO", "CPF deve ter 11 dígitos");
  return limpo;
}

export function validarData(valor: unknown): string {
  const m = typeof valor === "string" ? DATA_RE.exec(valor) : null;
  if (!m) throw new ErroDominio("VALIDACAO", "Data deve seguir YYYY-MM-DD");
  const [ano, mes, dia] = [Number(m[1]), Number(m[2]), Number(m[3])];
  if (mes < 1 || mes > 12 || dia < 1 || dia > diasNoMes(ano, mes)) throw new ErroDominio("VALIDACAO", "Data inexistente");
  return valor as string;
}

export function somarUmMes(data: string): string {
  const [, a, m, d] = DATA_RE.exec(validarData(data))!;
  const ano = Number(a), mes = Number(m), dia = Number(d);
  const anoDest = mes === 12 ? ano + 1 : ano, mesDest = mes === 12 ? 1 : mes + 1;
  return `${String(anoDest).padStart(4, "0")}-${String(mesDest).padStart(2, "0")}-${String(Math.min(dia, diasNoMes(anoDest, mesDest))).padStart(2, "0")}`;
}

export function parseIfMatch(header: string | undefined): number | undefined {
  if (header === undefined) return undefined;
  const m = IF_MATCH_RE.exec(header.trim());
  if (!m) throw new ErroDominio("VALIDACAO", 'If-Match deve usar o formato "v<N>"');
  return Number(m[1]);
}

export function validarNovoLote(corpo: unknown): LoteEntrada {
  const obj = exigirObjeto(corpo), codigo = normalizarTexto(obj.codigo), doses = obj.doses_totais;
  if (typeof doses !== "number" || !Number.isInteger(doses) || doses < 1) throw new ErroDominio("VALIDACAO", "doses_totais inválido");
  return { codigo, codigo_chave: codigo.toLowerCase(), vacina: normalizarTexto(obj.vacina), doses_totais: doses, validade: validarData(obj.validade) };
}

export function validarNovoAgendamento(corpo: unknown): AgendamentoEntrada {
  const obj = exigirObjeto(corpo), codigo_lote = normalizarTexto(obj.codigo_lote);
  return { cpf: normalizarCpf(obj.cpf), paciente: normalizarTexto(obj.paciente), codigo_lote, codigo_lote_chave: codigo_lote.toLowerCase(), data: validarData(obj.data) };
}

export function validarPatchAgendamento(corpo: unknown): PatchEntrada {
  const obj = exigirObjeto(corpo), res: PatchEntrada = {};
  if (obj.data !== undefined) res.data = validarData(obj.data);
  if (obj.codigo_lote !== undefined) {
    res.codigo_lote = normalizarTexto(obj.codigo_lote);
    res.codigo_lote_chave = res.codigo_lote.toLowerCase();
  }
  if (res.data === undefined && res.codigo_lote === undefined) throw new ErroDominio("VALIDACAO", "Informe data ou codigo_lote");
  return res;
}

export function validarFiltrosLotes(params: URLSearchParams): FiltroLotes {
  const f: FiltroLotes = {}, vacina = params.get("vacina"), disp = params.get("disponiveis");
  if (vacina !== null) f.vacina = normalizarTexto(vacina);
  if (disp !== null) {
    if (disp !== "true" && disp !== "false") throw new ErroDominio("VALIDACAO", "disponiveis deve ser true ou false");
    f.disponiveis = disp === "true";
  }
  return f;
}
