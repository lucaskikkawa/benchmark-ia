import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";
import {
  ErroGrade, normalizarCodigo, normalizarDisciplinas, parsearHistoricoCsv, validarOpcoes,
  type Disciplina, type ModoArredondamento, type OpcoesAnalise, type RegistroHistorico,
} from "./parser.ts";
import { analisarGrafo, cmpLex, validarGrafo, type DisciplinaBloqueada } from "./grafo.ts";

export { ErroGrade } from "./parser.ts";
export type { Disciplina, RegistroHistorico, ModoArredondamento, OpcoesAnalise, CodigoErroGrade } from "./parser.ts";
export type { DisciplinaBloqueada } from "./grafo.ts";

export interface CrSemestre { semestre: string; cr: number; }
export interface RelatorioGrade {
  creditosConcluidos: number; creditosObrigatoriosPendentes: number; cr: number | null;
  crPorSemestre: CrSemestre[]; elegiveis: string[]; bloqueadas: DisciplinaBloqueada[];
  semestresMinimosRestantes: number; planoProximoSemestre: string[];
}

const SEMESTRE_RE = /^\d{4}\.[12]$/;

function numeroParaDecimal(valor: number): { num: bigint; scale: number } {
  const [mantissa, expStr] = String(valor).split(/[eE]/);
  const exp = expStr !== undefined ? Number(expStr) : 0;
  const [intPart, frac = ""] = mantissa.split(".");
  const digitos = (intPart + frac).replace(/^\+/, "");
  const scale = frac.length - exp;
  return scale >= 0 ? { num: BigInt(digitos), scale } : { num: BigInt(digitos) * 10n ** BigInt(-scale), scale: 0 };
}

export function calcularCrExato(
  itens: Array<{ nota: number; creditos: number }>,
  modo: ModoArredondamento = "meio-para-cima",
): number | null {
  if (itens.length === 0) return null;
  let num = 0n, scale = 0, somaCred = 0n;
  for (const it of itens) {
    const dec = numeroParaDecimal(it.nota);
    const termo = dec.num * BigInt(it.creditos);
    if (dec.scale > scale) { num = num * 10n ** BigInt(dec.scale - scale) + termo; scale = dec.scale; }
    else if (dec.scale < scale) num += termo * 10n ** BigInt(scale - dec.scale);
    else num += termo;
    somaCred += BigInt(it.creditos);
  }
  const den = somaCred * 10n ** BigInt(scale);
  const num100 = num * 100n;
  let q = num100 / den;
  const dobroR = (num100 % den) * 2n;
  if (dobroR > den || (dobroR === den && (modo === "meio-para-cima" || q % 2n !== 0n))) q += 1n;
  return Number(q) / 100;
}

export function analisarGrade(disciplinas: Disciplina[], historico: RegistroHistorico[] | string, opcoes?: OpcoesAnalise): RelatorioGrade {
  const ops = validarOpcoes(opcoes);
  const mapa = normalizarDisciplinas(disciplinas);
  const grafo = validarGrafo(mapa);
  const registros = typeof historico === "string" ? parsearHistoricoCsv(historico) : historico;
  if (!Array.isArray(registros)) throw new ErroGrade("Histórico inválido", "HISTORICO_INVALIDO");
  const concluidas = new Set<string>(), cursandoBruto = new Set<string>(), pares = new Set<string>();
  const itensGlobal: Array<{ nota: number; creditos: number }> = [];
  const itensPorSem = new Map<string, Array<{ nota: number; creditos: number }>>();

  for (const reg of registros) {
    if (!reg || typeof reg.codigo !== "string") throw new ErroGrade("Registro inválido", "HISTORICO_INVALIDO");
    const cod = normalizarCodigo(reg.codigo), disc = mapa.get(cod);
    if (!disc) throw new ErroGrade(`Disciplina '${reg.codigo}' inexistente`, "HISTORICO_INVALIDO");
    if (typeof reg.semestre !== "string" || !SEMESTRE_RE.test(reg.semestre)) throw new ErroGrade("Semestre inválido", "HISTORICO_INVALIDO");
    const par = `${cod}\0${reg.semestre}`;
    if (pares.has(par)) throw new ErroGrade("Par duplicado", "HISTORICO_INVALIDO");
    pares.add(par);
    if (reg.status === "aprovado" || reg.status === "reprovado") {
      if (typeof reg.nota !== "number" || !Number.isFinite(reg.nota) || reg.nota < 0 || reg.nota > 10) throw new ErroGrade("Nota inválida", "HISTORICO_INVALIDO");
      if (ops.notaMinimaAprovacao !== undefined && ((reg.status === "aprovado" && reg.nota < ops.notaMinimaAprovacao) || (reg.status === "reprovado" && reg.nota >= ops.notaMinimaAprovacao))) {
        throw new ErroGrade("Nota incompatível com notaMinimaAprovacao", "HISTORICO_INVALIDO");
      }
      const item = { nota: reg.nota, creditos: disc.creditos };
      itensGlobal.push(item);
      (itensPorSem.get(reg.semestre) ?? itensPorSem.set(reg.semestre, []).get(reg.semestre)!).push(item);
      if (reg.status === "aprovado") concluidas.add(cod);
    } else if (reg.status === "trancado" || reg.status === "cursando") {
      if (reg.nota !== null) throw new ErroGrade("Nota deve ser null", "HISTORICO_INVALIDO");
      if (reg.status === "cursando") cursandoBruto.add(cod);
    } else throw new ErroGrade("Status inválido", "HISTORICO_INVALIDO");
  }

  const cursando = new Set<string>();
  for (const c of cursandoBruto) if (!concluidas.has(c)) cursando.add(c);
  let creditosConcluidos = 0, creditosObrigatoriosPendentes = 0;
  for (const d of mapa.values()) {
    if (concluidas.has(d.codigo)) creditosConcluidos += d.creditos;
    else if (d.obrigatoria) creditosObrigatoriosPendentes += d.creditos;
  }

  const ag = analisarGrafo(mapa, grafo, concluidas, cursando, creditosConcluidos);
  const ordenadas = [...ag.elegiveis].sort((a, b) =>
    ((ag.conjuntoU.has(b) ? 1 : 0) - (ag.conjuntoU.has(a) ? 1 : 0)) ||
    ((ag.alturaCritica.get(b) ?? 0) - (ag.alturaCritica.get(a) ?? 0)) ||
    ((mapa.get(b)!.obrigatoria ? 1 : 0) - (mapa.get(a)!.obrigatoria ? 1 : 0)) ||
    ((ag.dependentesDiretosNaoConcluidos.get(b) ?? 0) - (ag.dependentesDiretosNaoConcluidos.get(a) ?? 0)) ||
    (mapa.get(b)!.creditos - mapa.get(a)!.creditos) || cmpLex(a, b),
  );
  const planoProximoSemestre: string[] = [];
  let credPlano = 0;
  for (const cod of ordenadas) {
    const crd = mapa.get(cod)!.creditos;
    if (ops.maxCreditosSemestre === undefined || credPlano + crd <= ops.maxCreditosSemestre) { planoProximoSemestre.push(cod); credPlano += crd; }
  }
  const crPorSemestre: CrSemestre[] = Array.from(itensPorSem.entries())
    .sort(([a], [b]) => cmpLex(a, b))
    .map(([semestre, its]) => ({ semestre, cr: calcularCrExato(its, ops.arredondamento)! }));
  return {
    creditosConcluidos, creditosObrigatoriosPendentes, cr: calcularCrExato(itensGlobal, ops.arredondamento),
    crPorSemestre, elegiveis: ag.elegiveis, bloqueadas: ag.bloqueadas,
    semestresMinimosRestantes: ag.semestresMinimosRestantes, planoProximoSemestre,
  };
}

function executarCli(args: string[]): void {
  if (args.length < 2) { process.stderr.write("Uso: node grade.ts <grade.json> <historico.csv|json>\n"); process.exitCode = 1; return; }
  const [arqGrade, arqHist, ...rest] = args;
  const opcoes: OpcoesAnalise = {};
  for (let i = 0; i < rest.length; i += 1) {
    const flag = rest[i], valor = rest[++i];
    if (valor === undefined || valor.startsWith("--")) {
      process.stderr.write(`Valor ausente para ${flag}\n`);
      process.exitCode = 1;
      return;
    }
    if (flag === "--max-creditos") opcoes.maxCreditosSemestre = Number(valor);
    else if (flag === "--arredondamento") opcoes.arredondamento = valor as ModoArredondamento;
    else if (flag === "--nota-minima") opcoes.notaMinimaAprovacao = Number(valor);
    else { process.stderr.write(`Flag inválida: ${flag}\n`); process.exitCode = 1; return; }
  }
  try {
    const disciplinas = JSON.parse(readFileSync(arqGrade, "utf-8")) as Disciplina[];
    const bruto = readFileSync(arqHist, "utf-8");
    const hist = arqHist.toLowerCase().endsWith(".json") ? (JSON.parse(bruto) as RegistroHistorico[]) : bruto;
    process.stdout.write(`${JSON.stringify(analisarGrade(disciplinas, hist, opcoes))}\n`);
  } catch (err: unknown) {
    process.stderr.write(`${err instanceof ErroGrade ? JSON.stringify({ erro: err.codigo, mensagem: err.message }) : String(err)}\n`);
    process.exitCode = 1;
  }
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) executarCli(process.argv.slice(2));
