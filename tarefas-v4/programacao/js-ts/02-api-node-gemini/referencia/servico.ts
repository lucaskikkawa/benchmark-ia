import { ErroDominio, somarUmMes, type AgendamentoEntrada, type FiltroLotes, type LoteEntrada, type PatchEntrada } from "./validacao.ts";
import { criarRepositorio, type Agendamento, type Lote, type RepositorioVacinacao } from "./repositorio.ts";

export type ResultadoCriacao = { criado: boolean; agendamento: Agendamento };
export type ResumoVacina = {
  vacina: string; lotes: number; doses_totais: number; doses_disponiveis: number;
  agendados: number; concluidos: number; cancelados: number; taxa_utilizacao: number;
};

const cmpLex = (a: string, b: string): number => (a < b ? -1 : a > b ? 1 : 0);

export function calcularTaxaUtilizacao(utilizadas: number, totais: number): number {
  if (totais <= 0 || utilizadas <= 0) return 0;
  const num = BigInt(utilizadas) * 10000n, den = BigInt(totais);
  return Number(num / den + ((num % den) * 2n >= den ? 1n : 0n)) / 100;
}

export function criarServico(repo: RepositorioVacinacao = criarRepositorio()) {
  function exigirAtivo(id: string, versaoEsperada?: number): Agendamento {
    const ag = repo.obterAgendamento(id);
    if (!ag) throw new ErroDominio("NAO_ENCONTRADO", "Agendamento não encontrado");
    if (versaoEsperada !== undefined && ag.versao !== versaoEsperada) throw new ErroDominio("PRECONDICAO", "ETag divergente");
    if (ag.status !== "agendado") throw new ErroDominio("CONFLITO", "Agendamento não está ativo");
    return ag;
  }

  function validarReforco(cpf: string, vacina: string, data: string): void {
    const ultima = repo.ultimaConcluida(cpf, vacina);
    if (ultima !== undefined && data < somarUmMes(ultima)) throw new ErroDominio("REGRA_NEGOCIO", "Intervalo de reforço");
  }

  return {
    cadastrarLote: (e: LoteEntrada): Lote =>
      repo.salvarLote(e.codigo_chave, { codigo: e.codigo, vacina: e.vacina, doses_totais: e.doses_totais, doses_disponiveis: e.doses_totais, validade: e.validade }),
    listarLotes: (f: FiltroLotes = {}): Lote[] =>
      repo.listarLotes().filter((l) =>
        (f.vacina === undefined || l.vacina === f.vacina) &&
        (f.disponiveis === undefined || (f.disponiveis ? l.doses_disponiveis > 0 : l.doses_disponiveis === 0))),
    criarAgendamento(e: AgendamentoEntrada, chaveIdem?: string): ResultadoCriacao {
      const assinatura = JSON.stringify([e.cpf, e.paciente, e.codigo_lote_chave, e.data]);
      const reg = chaveIdem !== undefined ? repo.obterIdempotencia(chaveIdem) : undefined;
      if (reg) {
        if (reg.assinatura === assinatura) return { criado: false, agendamento: reg.agendamento };
        throw new ErroDominio("CONFLITO", "Idempotency-Key reutilizada com payload diferente");
      }
      const lote = repo.obterLote(e.codigo_lote_chave);
      if (!lote) throw new ErroDominio("NAO_ENCONTRADO", "Lote não encontrado");
      if (e.data > lote.validade) throw new ErroDominio("REGRA_NEGOCIO", "Lote vencido");
      if (lote.doses_disponiveis <= 0) throw new ErroDominio("CONFLITO", "Lote esgotado");
      if (repo.temAtivo(e.cpf, lote.vacina)) throw new ErroDominio("CONFLITO", "Agendamento ativo já existe");
      validarReforco(e.cpf, lote.vacina, e.data);
      repo.ajustarEstoque(e.codigo_lote_chave, -1);
      const agendamento = repo.criarAgendamento({ cpf: e.cpf, paciente: e.paciente, codigo_lote: lote.codigo, vacina: lote.vacina, data: e.data, status: "agendado" });
      if (chaveIdem !== undefined) repo.salvarIdempotencia(chaveIdem, { assinatura, agendamento });
      return { criado: true, agendamento };
    },
    obterAgendamento(id: string): Agendamento {
      const ag = repo.obterAgendamento(id);
      if (!ag) throw new ErroDominio("NAO_ENCONTRADO", "Agendamento não encontrado");
      return ag;
    },
    reagendar(id: string, patch: PatchEntrada, versaoEsperada?: number): Agendamento {
      const ag = exigirAtivo(id, versaoEsperada);
      const chaveAtual = ag.codigo_lote.toLowerCase(), chaveAlvo = patch.codigo_lote_chave ?? chaveAtual;
      const loteAlvo = repo.obterLote(chaveAlvo);
      if (!loteAlvo) throw new ErroDominio("NAO_ENCONTRADO", "Lote de destino não encontrado");
      if (loteAlvo.vacina !== ag.vacina) throw new ErroDominio("REGRA_NEGOCIO", "Lote de vacina diferente");
      const dataEfetiva = patch.data ?? ag.data;
      if (dataEfetiva > loteAlvo.validade) throw new ErroDominio("REGRA_NEGOCIO", "Lote vencido para a nova data");
      validarReforco(ag.cpf, ag.vacina, dataEfetiva);
      if (chaveAlvo !== chaveAtual) {
        if (loteAlvo.doses_disponiveis <= 0) throw new ErroDominio("CONFLITO", "Novo lote sem doses");
        repo.ajustarEstoque(chaveAtual, 1);
        repo.ajustarEstoque(chaveAlvo, -1);
      }
      return repo.atualizarAgendamento(id, { codigo_lote: loteAlvo.codigo, data: dataEfetiva }, versaoEsperada);
    },
    cancelar(id: string, versaoEsperada?: number): Agendamento {
      const ag = exigirAtivo(id, versaoEsperada);
      const atualizado = repo.atualizarAgendamento(id, { status: "cancelado" }, versaoEsperada);
      repo.ajustarEstoque(ag.codigo_lote.toLowerCase(), 1);
      return atualizado;
    },
    concluir: (id: string, versaoEsperada?: number): Agendamento => (exigirAtivo(id, versaoEsperada), repo.atualizarAgendamento(id, { status: "concluido" }, versaoEsperada)),
    resumo(): ResumoVacina[] {
      const mapa = new Map<string, Omit<ResumoVacina, "taxa_utilizacao">>();
      for (const l of repo.listarLotes()) {
        const it = mapa.get(l.vacina) ?? { vacina: l.vacina, lotes: 0, doses_totais: 0, doses_disponiveis: 0, agendados: 0, concluidos: 0, cancelados: 0 };
        it.lotes += 1; it.doses_totais += l.doses_totais; it.doses_disponiveis += l.doses_disponiveis;
        mapa.set(l.vacina, it);
      }
      for (const a of repo.listarAgendamentos()) {
        const it = mapa.get(a.vacina);
        if (it) it[a.status === "agendado" ? "agendados" : a.status === "concluido" ? "concluidos" : "cancelados"] += 1;
      }
      return Array.from(mapa.values())
        .sort((a, b) => cmpLex(a.vacina, b.vacina))
        .map((i) => ({ ...i, taxa_utilizacao: calcularTaxaUtilizacao(i.doses_totais - i.doses_disponiveis, i.doses_totais) }));
    },
  };
}

export type ServicoVacinacao = ReturnType<typeof criarServico>;
