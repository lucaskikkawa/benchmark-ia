import test from "node:test";
import assert from "node:assert/strict";
import http from "node:http";
import type { AddressInfo } from "node:net";
import {
  ErroDominio,
  normalizarCpf,
  normalizarTexto,
  parseIfMatch,
  somarUmMes,
  validarData,
  validarFiltrosLotes,
  validarNovoAgendamento,
  validarNovoLote,
  validarPatchAgendamento,
} from "../validacao.ts";
import { criarRepositorio } from "../repositorio.ts";
import { calcularTaxaUtilizacao, criarServico } from "../servico.ts";
import { criarServidor, erroParaStatus } from "../servidor.ts";

async function iniciarServidor() {
  const server = criarServidor();
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", () => resolve()));
  const { port } = server.address() as AddressInfo;
  const baseUrl = `http://127.0.0.1:${port}`;
  const req = async (method: string, path: string, body?: unknown, headers: Record<string, string> = {}) => {
    const raw = typeof body === "string" ? body : body !== undefined ? JSON.stringify(body) : undefined;
    const res = await fetch(`${baseUrl}${path}`, {
      method,
      headers: { ...(raw !== undefined ? { "Content-Type": "application/json" } : {}), ...headers },
      body: raw,
    });
    const json = await res.json();
    return { status: res.status, headers: res.headers, body: json };
  };
  const fechar = () => new Promise<void>((resolve) => server.close(() => resolve()));
  return { server, req, fechar };
}

function assertErroCodigo(fn: () => unknown, codigo: string): void {
  assert.throws(fn, (err: unknown) => err instanceof ErroDominio && err.codigo === codigo);
}

// =============================================================================
// ETAPA 1 — validacao.ts (4 testes isolados)
// =============================================================================

test("etapa1: normalizarTexto (NFC/espacos), normalizarCpf e parseIfMatch", () => {
  assert.equal(normalizarTexto("  Jose\u0301\t\n  Maria  "), "Jos\u00E9 Maria");
  assertErroCodigo(() => normalizarTexto("   "), "VALIDACAO");
  assertErroCodigo(() => normalizarTexto(123), "VALIDACAO");

  assert.equal(normalizarCpf("123.456.789-01"), "12345678901");
  assert.equal(normalizarCpf("12345678901"), "12345678901");
  assertErroCodigo(() => normalizarCpf("123.456.789-0"), "VALIDACAO");
  assertErroCodigo(() => normalizarCpf("1234567890a"), "VALIDACAO");

  assert.equal(parseIfMatch(undefined), undefined);
  assert.equal(parseIfMatch('  "v12"  '), 12);
  assertErroCodigo(() => parseIfMatch('"v0"'), "VALIDACAO");
  assertErroCodigo(() => parseIfMatch("v1"), "VALIDACAO");
});

test("etapa1: validarData e somarUmMes com bissexto e fim de mes", () => {
  assert.equal(validarData("2024-02-29"), "2024-02-29");
  assertErroCodigo(() => validarData("2025-02-29"), "VALIDACAO");
  assertErroCodigo(() => validarData("2025-04-31"), "VALIDACAO");
  assertErroCodigo(() => validarData("2025-13-01"), "VALIDACAO");

  assert.equal(somarUmMes("2024-01-31"), "2024-02-29");
  assert.equal(somarUmMes("2025-01-31"), "2025-02-28");
  assert.equal(somarUmMes("2025-03-31"), "2025-04-30");
  assert.equal(somarUmMes("2025-12-31"), "2026-01-31");
});

test("etapa1: validarNovoLote, validarNovoAgendamento e validarPatchAgendamento", () => {
  const lote = validarNovoLote({ codigo: "  L-A1 ", vacina: "  Gripe\t2026 ", doses_totais: 10, validade: "2026-12-31" });
  assert.deepEqual(lote, { codigo: "L-A1", codigo_chave: "l-a1", vacina: "Gripe 2026", doses_totais: 10, validade: "2026-12-31" });
  assertErroCodigo(() => validarNovoLote({ codigo: "L1", vacina: "V", doses_totais: 0, validade: "2026-12-31" }), "VALIDACAO");
  assertErroCodigo(() => validarNovoLote([]), "VALIDACAO");

  const ag = validarNovoAgendamento({ cpf: "111.222.333-44", paciente: "  Ana ", codigo_lote: " L-A1 ", data: "2026-06-01" });
  assert.deepEqual(ag, { cpf: "11122233344", paciente: "Ana", codigo_lote: "L-A1", codigo_lote_chave: "l-a1", data: "2026-06-01" });

  assert.deepEqual(validarPatchAgendamento({ data: "2026-06-10" }), { data: "2026-06-10" });
  assert.deepEqual(validarPatchAgendamento({ codigo_lote: " L-B2 " }), { codigo_lote: "L-B2", codigo_lote_chave: "l-b2" });
  assertErroCodigo(() => validarPatchAgendamento({}), "VALIDACAO");
});

test("etapa1: validarFiltrosLotes", () => {
  assert.deepEqual(validarFiltrosLotes(new URLSearchParams("vacina=++Gripe++&disponiveis=true")), { vacina: "Gripe", disponiveis: true });
  assert.deepEqual(validarFiltrosLotes(new URLSearchParams("disponiveis=false")), { disponiveis: false });
  assertErroCodigo(() => validarFiltrosLotes(new URLSearchParams("disponiveis=1")), "VALIDACAO");
  assertErroCodigo(() => validarFiltrosLotes(new URLSearchParams("vacina=   ")), "VALIDACAO");
});

// =============================================================================
// ETAPA 2 — repositorio.ts (3 testes isolados)
// =============================================================================

test("etapa2: repositorio controla lotes, estoque e copias defensivas", () => {
  const repo = criarRepositorio();
  const salvo = repo.salvarLote("l2", { codigo: "L2", vacina: "V", doses_totais: 2, doses_disponiveis: 2, validade: "2026-12-31" });
  repo.salvarLote("l1", { codigo: "L1", vacina: "V", doses_totais: 1, doses_disponiveis: 1, validade: "2026-12-31" });
  salvo.doses_disponiveis = 999; // mutação externa não pode vazar

  assert.deepEqual(repo.listarLotes().map((l) => l.codigo), ["L1", "L2"]);
  assert.equal(repo.obterLote("l2")?.doses_disponiveis, 2);
  assertErroCodigo(() => repo.salvarLote("l1", salvo), "CONFLITO");

  repo.ajustarEstoque("l1", -1);
  assert.equal(repo.obterLote("l1")?.doses_disponiveis, 0);
  assertErroCodigo(() => repo.ajustarEstoque("l1", -1), "CONFLITO");
  assertErroCodigo(() => repo.ajustarEstoque("inexistente", 1), "NAO_ENCONTRADO");
});

test("etapa2: repositorio versionamento otimista, ativos e ultimaConcluida", () => {
  const repo = criarRepositorio();
  const ag = repo.criarAgendamento({
    cpf: "11122233344", paciente: "Ana", codigo_lote: "L1", vacina: "V", data: "2026-05-10", status: "agendado",
  });
  assert.equal(ag.id, "AG-0001");
  assert.equal(ag.versao, 1);
  assert.equal(repo.temAtivo("11122233344", "V"), true);

  assertErroCodigo(() => repo.atualizarAgendamento(ag.id, { data: "2026-05-12" }, 2), "PRECONDICAO");
  const v2 = repo.atualizarAgendamento(ag.id, { status: "concluido" }, 1);
  assert.equal(v2.versao, 2);
  assert.equal(repo.temAtivo("11122233344", "V"), false);
  assert.equal(repo.ultimaConcluida("11122233344", "V"), "2026-05-10");
});

test("etapa2: repositorio registra idempotencia com copia defensiva", () => {
  const repo = criarRepositorio();
  const ag = repo.criarAgendamento({
    cpf: "11122233344", paciente: "Ana", codigo_lote: "L1", vacina: "V", data: "2026-05-10", status: "agendado",
  });
  repo.salvarIdempotencia("k1", { assinatura: "sig", agendamento: ag });
  const reg = repo.obterIdempotencia("k1")!;
  reg.agendamento.paciente = "MUTADO";
  assert.equal(repo.obterIdempotencia("k1")?.agendamento.paciente, "Ana");
});

// =============================================================================
// ETAPA 3 — servico.ts (4 testes isolados)
// =============================================================================

test("etapa3: calcularTaxaUtilizacao half-up exato com BigInt", () => {
  assert.equal(calcularTaxaUtilizacao(0, 10), 0);
  assert.equal(calcularTaxaUtilizacao(5, 0), 0);
  assert.equal(calcularTaxaUtilizacao(1, 3), 33.33);
  assert.equal(calcularTaxaUtilizacao(2, 3), 66.67);
  // Exatamente 0.005% -> half-up para 0.01%
  assert.equal(calcularTaxaUtilizacao(1, 20000), 0.01);
  // 1/8 = 12.50%
  assert.equal(calcularTaxaUtilizacao(1, 8), 12.5);
});

test("etapa3: servico regras de validade, estoque, duplicidade ativa e reforco de 1 mes", () => {
  const svc = criarServico();
  svc.cadastrarLote({ codigo: "L1", codigo_chave: "l1", vacina: "Gripe", doses_totais: 2, validade: "2024-03-15" });

  // Data após validade -> REGRA_NEGOCIO
  assertErroCodigo(() => svc.criarAgendamento({
    cpf: "11122233344", paciente: "Ana", codigo_lote: "L1", codigo_lote_chave: "l1", data: "2024-03-16",
  }), "REGRA_NEGOCIO");

  const { agendamento: a1 } = svc.criarAgendamento({
    cpf: "11122233344", paciente: "Ana", codigo_lote: "L1", codigo_lote_chave: "l1", data: "2024-01-31",
  });
  // Já possui agendamento ativo -> CONFLITO
  assertErroCodigo(() => svc.criarAgendamento({
    cpf: "11122233344", paciente: "Ana", codigo_lote: "L1", codigo_lote_chave: "l1", data: "2024-02-01",
  }), "CONFLITO");

  svc.concluir(a1.id, 1);
  // 2024-01-31 + 1 mês = 2024-02-29 (bissexto): 2024-02-28 bloqueado, 2024-02-29 permitido
  assertErroCodigo(() => svc.criarAgendamento({
    cpf: "11122233344", paciente: "Ana", codigo_lote: "L1", codigo_lote_chave: "l1", data: "2024-02-28",
  }), "REGRA_NEGOCIO");
  const { agendamento: a2 } = svc.criarAgendamento({
    cpf: "11122233344", paciente: "Ana", codigo_lote: "L1", codigo_lote_chave: "l1", data: "2024-02-29",
  });
  assert.equal(a2.data, "2024-02-29");
});

test("etapa3: servico reagendar troca lote atomicamente e rejeita vacina diferente ou sem doses", () => {
  const svc = criarServico();
  svc.cadastrarLote({ codigo: "L1", codigo_chave: "l1", vacina: "Gripe", doses_totais: 1, validade: "2026-12-31" });
  svc.cadastrarLote({ codigo: "L2", codigo_chave: "l2", vacina: "Gripe", doses_totais: 1, validade: "2026-12-31" });
  svc.cadastrarLote({ codigo: "OUTRA", codigo_chave: "outra", vacina: "Tetano", doses_totais: 5, validade: "2026-12-31" });

  const { agendamento: a1 } = svc.criarAgendamento({
    cpf: "11122233344", paciente: "Ana", codigo_lote: "L1", codigo_lote_chave: "l1", data: "2026-05-01",
  });
  assertErroCodigo(() => svc.reagendar(a1.id, { codigo_lote: "OUTRA", codigo_lote_chave: "outra" }, 1), "REGRA_NEGOCIO");

  const reag = svc.reagendar(a1.id, { codigo_lote: "L2", codigo_lote_chave: "l2", data: "2026-06-01" }, 1);
  assert.equal(reag.codigo_lote, "L2");
  assert.equal(reag.versao, 2);
  assert.deepEqual(svc.listarLotes({ disponiveis: true }).map((l) => l.codigo), ["L1", "OUTRA"]);
  assert.deepEqual(svc.listarLotes({ disponiveis: false }).map((l) => l.codigo), ["L2"]);
});

test("etapa3: servico idempotencia, cancelamento com devolucao e resumo", () => {
  const svc = criarServico();
  svc.cadastrarLote({ codigo: "L1", codigo_chave: "l1", vacina: "Covid", doses_totais: 3, validade: "2026-12-31" });
  const entrada = { cpf: "11122233344", paciente: "Ana", codigo_lote: "L1", codigo_lote_chave: "l1", data: "2026-06-01" };

  const c1 = svc.criarAgendamento(entrada, "idem-1");
  const c2 = svc.criarAgendamento(entrada, "idem-1");
  assert.equal(c1.criado, true);
  assert.equal(c2.criado, false);
  assert.equal(c2.agendamento.id, c1.agendamento.id);
  assertErroCodigo(() => svc.criarAgendamento({ ...entrada, data: "2026-06-02" }, "idem-1"), "CONFLITO");

  svc.cancelar(c1.agendamento.id, 1);
  const { agendamento: a2 } = svc.criarAgendamento(entrada);
  svc.concluir(a2.id, 1);

  assert.deepEqual(svc.resumo(), [{
    vacina: "Covid", lotes: 1, doses_totais: 3, doses_disponiveis: 2,
    agendados: 0, concluidos: 1, cancelados: 1, taxa_utilizacao: 33.33,
  }]);
});

// =============================================================================
// INTEGRAÇÃO — servidor.ts ponta a ponta via HTTP (11 testes)
// =============================================================================

test("integracao: erroParaStatus mapeia todos os codigos de ErroDominio e erro desconhecido", () => {
  assert.equal(erroParaStatus(new ErroDominio("VALIDACAO", "x")).status, 400);
  assert.equal(erroParaStatus(new ErroDominio("NAO_ENCONTRADO", "x")).status, 404);
  assert.equal(erroParaStatus(new ErroDominio("CONFLITO", "x")).status, 409);
  assert.equal(erroParaStatus(new ErroDominio("PRECONDICAO", "x")).status, 412);
  assert.equal(erroParaStatus(new ErroDominio("REGRA_NEGOCIO", "x")).status, 422);
  assert.equal(erroParaStatus(new Error("inesperado")).status, 500);
});

test("integracao: POST/GET /lotes com normalizacao, duplicidade 409 e filtros validados", async () => {
  const { req, fechar } = await iniciarServidor();
  try {
    const r1 = await req("POST", "/lotes", { codigo: "  L-02 ", vacina: "  Gripe\tSul ", doses_totais: 2, validade: "2026-12-31" });
    assert.equal(r1.status, 201);
    assert.equal(r1.body.codigo, "L-02");
    assert.equal(r1.body.doses_disponiveis, 2);

    const dup = await req("POST", "/lotes", { codigo: "l-02", vacina: "Outra", doses_totais: 1, validade: "2026-12-31" });
    assert.equal(dup.status, 409);

    await req("POST", "/lotes", { codigo: "L-01", vacina: "Covid", doses_totais: 1, validade: "2026-12-31" });
    const lista = await req("GET", "/lotes");
    assert.deepEqual(lista.body.lotes.map((l: { codigo: string }) => l.codigo), ["L-01", "L-02"]);

    const filtrada = await req("GET", "/lotes?vacina=Gripe%20Sul&disponiveis=true");
    assert.equal(filtrada.status, 200);
    assert.equal(filtrada.body.lotes.length, 1);

    const inv = await req("GET", "/lotes?disponiveis=talvez");
    assert.equal(inv.status, 400);
  } finally { await fechar(); }
});

test("integracao: POST /agendamentos cria 201 com ETag e Idempotency-Key retorna 200 ou 409", async () => {
  const { req, fechar } = await iniciarServidor();
  try {
    await req("POST", "/lotes", { codigo: "L1", vacina: "Gripe", doses_totais: 2, validade: "2026-12-31" });
    const body = { cpf: "123.456.789-01", paciente: "  Ana\tSilva ", codigo_lote: "l1", data: "2026-06-01" };

    const r1 = await req("POST", "/agendamentos", body, { "Idempotency-Key": "  chave-1  " });
    assert.equal(r1.status, 201);
    assert.equal(r1.headers.get("etag"), '"v1"');
    assert.equal(r1.body.codigo_lote, "L1");
    assert.equal(r1.body.cpf, "12345678901");

    const r2 = await req("POST", "/agendamentos", { ...body, paciente: "Ana Silva", codigo_lote: "L1" }, { "Idempotency-Key": "chave-1" });
    assert.equal(r2.status, 200);
    assert.equal(r2.body.id, r1.body.id);

    const r3 = await req("POST", "/agendamentos", { ...body, data: "2026-06-02" }, { "Idempotency-Key": "chave-1" });
    assert.equal(r3.status, 409);

    const rBlank = await req("POST", "/agendamentos", body, { "Idempotency-Key": "   " });
    assert.equal(rBlank.status, 400);
  } finally { await fechar(); }
});

test("integracao: GET e PATCH /agendamentos/:id com If-Match, ETag e troca atomica de lote", async () => {
  const { req, fechar } = await iniciarServidor();
  try {
    await req("POST", "/lotes", { codigo: "L1", vacina: "Gripe", doses_totais: 1, validade: "2026-12-31" });
    await req("POST", "/lotes", { codigo: "L2", vacina: "Gripe", doses_totais: 1, validade: "2026-12-31" });
    const ag = await req("POST", "/agendamentos", { cpf: "11122233344", paciente: "Bia", codigo_lote: "L1", data: "2026-06-01" });

    const getRes = await req("GET", `/agendamentos/${ag.body.id}`);
    assert.equal(getRes.status, 200);
    assert.equal(getRes.headers.get("etag"), '"v1"');

    // If-Match errado -> 412; malformado -> 400
    assert.equal((await req("PATCH", `/agendamentos/${ag.body.id}`, { data: "2026-06-05" }, { "If-Match": '"v9"' })).status, 412);
    assert.equal((await req("PATCH", `/agendamentos/${ag.body.id}`, { data: "2026-06-05" }, { "If-Match": "v1" })).status, 400);

    const patch = await req("PATCH", `/agendamentos/${ag.body.id}`, { codigo_lote: "l2", data: "2026-06-05" }, { "If-Match": '"v1"' });
    assert.equal(patch.status, 200);
    assert.equal(patch.headers.get("etag"), '"v2"');
    assert.equal(patch.body.codigo_lote, "L2");

    const lotes = await req("GET", "/lotes");
    assert.equal(lotes.body.lotes[0].doses_disponiveis, 1); // L1 devolvida
    assert.equal(lotes.body.lotes[1].doses_disponiveis, 0); // L2 consumida
  } finally { await fechar(); }
});

test("integracao: DELETE /agendamentos/:id devolve dose e bloqueia segundo cancelamento (409)", async () => {
  const { req, fechar } = await iniciarServidor();
  try {
    await req("POST", "/lotes", { codigo: "L1", vacina: "Gripe", doses_totais: 1, validade: "2026-12-31" });
    const ag = await req("POST", "/agendamentos", { cpf: "11122233344", paciente: "Caio", codigo_lote: "L1", data: "2026-06-01" });

    const del = await req("DELETE", `/agendamentos/${ag.body.id}`, undefined, { "If-Match": '"v1"' });
    assert.equal(del.status, 200);
    assert.equal(del.body.status, "cancelado");
    assert.equal(del.headers.get("etag"), '"v2"');

    // Cancelar novamente -> 409
    assert.equal((await req("DELETE", `/agendamentos/${ag.body.id}`, undefined, { "If-Match": '"v2"' })).status, 409);
    // Estoque devolvido permite novo agendamento
    const novo = await req("POST", "/agendamentos", { cpf: "11122233344", paciente: "Caio", codigo_lote: "L1", data: "2026-06-02" });
    assert.equal(novo.status, 201);
  } finally { await fechar(); }
});

test("integracao: POST /agendamentos/:id/concluir aplica regra de reforco 1 mes calendario", async () => {
  const { req, fechar } = await iniciarServidor();
  try {
    await req("POST", "/lotes", { codigo: "L1", vacina: "Hepatite", doses_totais: 3, validade: "2025-12-31" });
    const ag = await req("POST", "/agendamentos", { cpf: "99988877766", paciente: "Duda", codigo_lote: "L1", data: "2025-01-31" });
    const conc = await req("POST", `/agendamentos/${ag.body.id}/concluir`, undefined, { "If-Match": '"v1"' });
    assert.equal(conc.status, 200);
    assert.equal(conc.body.status, "concluido");
    assert.equal(conc.headers.get("etag"), '"v2"');

    // 2025 não é bissexto -> 2025-01-31 + 1 mês = 2025-02-28
    assert.equal((await req("POST", "/agendamentos", { cpf: "99988877766", paciente: "Duda", codigo_lote: "L1", data: "2025-02-27" })).status, 422);
    assert.equal((await req("POST", "/agendamentos", { cpf: "99988877766", paciente: "Duda", codigo_lote: "L1", data: "2025-02-28" })).status, 201);
  } finally { await fechar(); }
});

test("integracao: GET /resumo consolida multiplas vacinas ordenadas com taxa_utilizacao", async () => {
  const { req, fechar } = await iniciarServidor();
  try {
    await req("POST", "/lotes", { codigo: "L1", vacina: "Zika", doses_totais: 3, validade: "2026-12-31" });
    await req("POST", "/lotes", { codigo: "L2", vacina: "Alfa", doses_totais: 2, validade: "2026-12-31" });
    const a1 = await req("POST", "/agendamentos", { cpf: "10000000001", paciente: "P1", codigo_lote: "L1", data: "2026-06-01" });
    const a2 = await req("POST", "/agendamentos", { cpf: "10000000002", paciente: "P2", codigo_lote: "L1", data: "2026-06-01" });
    await req("POST", `/agendamentos/${a1.body.id}/concluir`);
    await req("DELETE", `/agendamentos/${a2.body.id}`);

    const res = await req("GET", "/resumo");
    assert.equal(res.status, 200);
    assert.deepEqual(res.body.vacinas, [
      { vacina: "Alfa", lotes: 1, doses_totais: 2, doses_disponiveis: 2, agendados: 0, concluidos: 0, cancelados: 0, taxa_utilizacao: 0 },
      { vacina: "Zika", lotes: 1, doses_totais: 3, doses_disponiveis: 2, agendados: 0, concluidos: 1, cancelados: 1, taxa_utilizacao: 33.33 },
    ]);
  } finally { await fechar(); }
});

test("integracao: JSON malformado retorna 400 e rotas/metodos invalidos retornam 404 e 405", async () => {
  const { req, fechar } = await iniciarServidor();
  try {
    assert.equal((await req("POST", "/lotes", "{json quebrado")).status, 400);
    assert.equal((await req("DELETE", "/lotes")).status, 405);
    assert.equal((await req("POST", "/resumo")).status, 405);
    assert.equal((await req("GET", "/agendamentos")).status, 405);
    assert.equal((await req("GET", "/agendamentos/AG-0001/concluir")).status, 405);
    assert.equal((await req("PUT", "/agendamentos/AG-0001")).status, 405);
    assert.equal((await req("GET", "/nao-existe")).status, 404);
  } finally { await fechar(); }
});

test("integracao: lote esgotado retorna 409 e lote vencido retorna 422", async () => {
  const { req, fechar } = await iniciarServidor();
  try {
    await req("POST", "/lotes", { codigo: "L1", vacina: "Gripe", doses_totais: 1, validade: "2026-06-10" });
    assert.equal((await req("POST", "/agendamentos", { cpf: "10000000001", paciente: "P1", codigo_lote: "L1", data: "2026-06-11" })).status, 422);
    assert.equal((await req("POST", "/agendamentos", { cpf: "10000000001", paciente: "P1", codigo_lote: "L1", data: "2026-06-10" })).status, 201);
    assert.equal((await req("POST", "/agendamentos", { cpf: "10000000002", paciente: "P2", codigo_lote: "L1", data: "2026-06-10" })).status, 409);
  } finally { await fechar(); }
});

test("integracao: agendamento inexistente retorna 404 em GET, PATCH, DELETE e concluir", async () => {
  const { req, fechar } = await iniciarServidor();
  try {
    assert.equal((await req("GET", "/agendamentos/AG-9999")).status, 404);
    assert.equal((await req("PATCH", "/agendamentos/AG-9999", { data: "2026-06-01" })).status, 404);
    assert.equal((await req("DELETE", "/agendamentos/AG-9999")).status, 404);
    assert.equal((await req("POST", "/agendamentos/AG-9999/concluir")).status, 404);
  } finally { await fechar(); }
});

test("integracao: servidor injeta ServicoVacinacao customizado e decodifica ID URL-encoded", async () => {
  const svc = criarServico();
  svc.cadastrarLote({ codigo: "L1", codigo_chave: "l1", vacina: "Febre", doses_totais: 2, validade: "2026-12-31" });
  const { agendamento } = svc.criarAgendamento({
    cpf: "22233344455", paciente: "Eva", codigo_lote: "L1", codigo_lote_chave: "l1", data: "2026-06-01",
  });
  const server = criarServidor(svc);
  await new Promise<void>((r) => server.listen(0, "127.0.0.1", () => r()));
  const { port } = server.address() as AddressInfo;
  try {
    const res = await fetch(`http://127.0.0.1:${port}/agendamentos/${encodeURIComponent(agendamento.id)}`);
    assert.equal(res.status, 200);
    const body = await res.json();
    assert.equal(body.paciente, "Eva");

    const bad = await fetch(`http://127.0.0.1:${port}/agendamentos/%E0%A4%A`);
    assert.equal(bad.status, 400);
  } finally {
    await new Promise<void>((r) => server.close(() => r()));
  }
});
