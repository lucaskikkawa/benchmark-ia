import { ErroDominio } from "./validacao.ts";

export type StatusAgendamento = "agendado" | "cancelado" | "concluido";
export type Lote = { codigo: string; vacina: string; doses_totais: number; doses_disponiveis: number; validade: string };
export type Agendamento = { id: string; cpf: string; paciente: string; codigo_lote: string; vacina: string; data: string; status: StatusAgendamento; versao: number };
export type RegistroIdempotencia = { assinatura: string; agendamento: Agendamento };

const cmpLex = (a: string, b: string): number => (a < b ? -1 : a > b ? 1 : 0);
const chaveCV = (cpf: string, vacina: string): string => `${cpf}\0${vacina}`;
const clonar = <T extends object>(v: T | undefined): T | undefined => (v ? { ...v } : undefined);

export function criarRepositorio() {
  const lotes = new Map<string, Lote>();
  const agendamentos: Agendamento[] = [];
  const porId = new Map<string, Agendamento>();
  const ativos = new Set<string>();
  const concluidas = new Map<string, string>();
  const idempotencia = new Map<string, RegistroIdempotencia>();
  let seq = 0;

  return {
    salvarLote(codigoChave: string, lote: Lote): Lote {
      if (lotes.has(codigoChave)) throw new ErroDominio("CONFLITO", "Código de lote já cadastrado");
      lotes.set(codigoChave, { ...lote });
      return { ...lote };
    },
    obterLote: (codigoChave: string): Lote | undefined => clonar(lotes.get(codigoChave)),
    listarLotes: (): Lote[] => Array.from(lotes.values()).sort((a, b) => cmpLex(a.codigo, b.codigo)).map((l) => ({ ...l })),
    ajustarEstoque(codigoChave: string, delta: number): void {
      const lote = lotes.get(codigoChave);
      if (!lote) throw new ErroDominio("NAO_ENCONTRADO", "Lote não encontrado");
      if (lote.doses_disponiveis + delta < 0) throw new ErroDominio("CONFLITO", "Lote sem doses disponíveis");
      lote.doses_disponiveis += delta;
    },
    criarAgendamento(dados: Omit<Agendamento, "id" | "versao">): Agendamento {
      seq += 1;
      const ag: Agendamento = { ...dados, id: `AG-${String(seq).padStart(4, "0")}`, versao: 1 };
      agendamentos.push(ag);
      porId.set(ag.id, ag);
      if (ag.status === "agendado") ativos.add(chaveCV(ag.cpf, ag.vacina));
      return { ...ag };
    },
    obterAgendamento: (id: string): Agendamento | undefined => clonar(porId.get(id)),
    listarAgendamentos: (): Agendamento[] => agendamentos.map((a) => ({ ...a })),
    atualizarAgendamento(id: string, mudancas: Partial<Pick<Agendamento, "codigo_lote" | "data" | "status">>, versaoEsperada?: number): Agendamento {
      const ag = porId.get(id);
      if (!ag) throw new ErroDominio("NAO_ENCONTRADO", "Agendamento não encontrado");
      if (versaoEsperada !== undefined && ag.versao !== versaoEsperada) throw new ErroDominio("PRECONDICAO", "Versão divergente");
      if (mudancas.codigo_lote !== undefined) ag.codigo_lote = mudancas.codigo_lote;
      if (mudancas.data !== undefined) ag.data = mudancas.data;
      if (mudancas.status !== undefined) ag.status = mudancas.status;
      ag.versao += 1;
      const cv = chaveCV(ag.cpf, ag.vacina);
      if (ag.status !== "agendado") ativos.delete(cv);
      if (ag.status === "concluido" && (concluidas.get(cv) ?? "") < ag.data) concluidas.set(cv, ag.data);
      return { ...ag };
    },
    temAtivo: (cpf: string, vacina: string): boolean => ativos.has(chaveCV(cpf, vacina)),
    ultimaConcluida: (cpf: string, vacina: string): string | undefined => concluidas.get(chaveCV(cpf, vacina)),
    obterIdempotencia: (chave: string): RegistroIdempotencia | undefined => {
      const r = idempotencia.get(chave);
      return r ? { assinatura: r.assinatura, agendamento: { ...r.agendamento } } : undefined;
    },
    salvarIdempotencia: (chave: string, r: RegistroIdempotencia): void => {
      idempotencia.set(chave, { assinatura: r.assinatura, agendamento: { ...r.agendamento } });
    },
  };
}

export type RepositorioVacinacao = ReturnType<typeof criarRepositorio>;
