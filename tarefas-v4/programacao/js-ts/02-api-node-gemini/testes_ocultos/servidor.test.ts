import test from "node:test";
import assert from "node:assert/strict";
import http from "node:http";
import type { AddressInfo } from "node:net";
import { criarServidor } from "../servidor.ts";

interface Resp {
  status: number;
  contentType: string;
  body: any;
}

async function comServidor(fn: (req: (metodo: string, caminho: string, body?: unknown) => Promise<Resp>) => Promise<void>) {
  const srv = criarServidor();
  await new Promise<void>((resolve, reject) => {
    srv.once("error", reject);
    srv.listen(0, "127.0.0.1", () => {
      srv.off("error", reject);
      resolve();
    });
  });
  const { port } = srv.address() as AddressInfo;

  const requisitar = (metodo: string, caminho: string, body?: unknown): Promise<Resp> =>
    new Promise((resolve, reject) => {
      const bruto =
        body === undefined ? undefined : typeof body === "string" ? body : JSON.stringify(body);
      const r = http.request(
        {
          hostname: "127.0.0.1",
          port,
          path: caminho,
          method: metodo,
          headers:
            bruto !== undefined
              ? { "Content-Type": "application/json", "Content-Length": Buffer.byteLength(bruto) }
              : undefined,
        },
        (res) => {
          const chunks: Buffer[] = [];
          res.on("error", reject);
          res.on("data", (c: Buffer) => chunks.push(c));
          res.on("end", () => {
            try {
              const body = JSON.parse(Buffer.concat(chunks).toString("utf-8"));
              resolve({
                status: res.statusCode ?? 0,
                contentType: String(res.headers["content-type"] ?? ""),
                body,
              });
            } catch (erro) {
              reject(erro);
            }
          });
        },
      );
      r.on("error", reject);
      if (bruto !== undefined) r.write(bruto);
      r.end();
    });

  try {
    await fn(requisitar);
  } finally {
    await new Promise<void>((resolve, reject) => srv.close((e) => (e ? reject(e) : resolve())));
  }
}

test("GET /saude retorna 200 ok com content-type JSON", async () => {
  await comServidor(async (req) => {
    const r = await req("GET", "/saude");
    assert.equal(r.status, 200);
    assert.ok(r.contentType.includes("application/json"));
    assert.deepEqual(r.body, { status: "ok" });
  });
});

test("cadastro de lotes, listagem ordenada e filtro por vacina", async () => {
  await comServidor(async (req) => {
    const r1 = await req("POST", "/lotes", { codigo: "L-B", vacina: "Febre Amarela", doses_totais: 20, validade: "2026-10-01" });
    assert.equal(r1.status, 201);
    assert.equal(r1.body.doses_disponiveis, 20);

    const r2 = await req("POST", "/lotes", { codigo: "L-A", vacina: "Influenza", doses_totais: 50, validade: "2026-12-31" });
    assert.equal(r2.status, 201);

    const dup = await req("POST", "/lotes", { codigo: "L-A", vacina: "Influenza", doses_totais: 10, validade: "2026-12-31" });
    assert.equal(dup.status, 409);

    const todos = await req("GET", "/lotes");
    assert.equal(todos.status, 200);
    assert.deepEqual(todos.body.lotes.map((l: any) => l.codigo), ["L-A", "L-B"]);

    const filtrados = await req("GET", "/lotes?vacina=Influenza");
    assert.equal(filtrados.body.lotes.length, 1);
    assert.equal(filtrados.body.lotes[0].codigo, "L-A");
  });
});

test("validacao de lotes rejeita doses invalidas e datas inexistentes", async () => {
  await comServidor(async (req) => {
    assert.equal((await req("POST", "/lotes", { codigo: "L1", vacina: "V", doses_totais: 0, validade: "2026-05-01" })).status, 400);
    assert.equal((await req("POST", "/lotes", { codigo: "L1", vacina: "V", doses_totais: 1.5, validade: "2026-05-01" })).status, 400);
    assert.equal((await req("POST", "/lotes", { codigo: "L1", vacina: "V", doses_totais: 5, validade: "2026-02-30" })).status, 400);
    assert.equal((await req("POST", "/lotes", { codigo: "  ", vacina: "V", doses_totais: 5, validade: "2026-05-01" })).status, 400);
  });
});

test("agendamento decrementa estoque e normaliza CPF", async () => {
  await comServidor(async (req) => {
    await req("POST", "/lotes", { codigo: "L1", vacina: "Hepatite B", doses_totais: 2, validade: "2026-08-15" });
    const ag = await req("POST", "/agendamentos", {
      cpf: "123.456.789-01",
      paciente: "João da Silva",
      codigo_lote: "L1",
      data: "2026-08-15", // exatamente no dia da validade -> permitido!
    });
    assert.equal(ag.status, 201);
    assert.equal(ag.body.cpf, "12345678901");
    assert.equal(ag.body.vacina, "Hepatite B");
    assert.equal(ag.body.status, "agendado");

    const lotes = await req("GET", "/lotes");
    assert.equal(lotes.body.lotes[0].doses_disponiveis, 1);
  });
});

test("agendamento rejeita lote inexistente (404), vencido (422) e esgotado (409)", async () => {
  await comServidor(async (req) => {
    await req("POST", "/lotes", { codigo: "L1", vacina: "Tétano", doses_totais: 1, validade: "2026-06-10" });

    assert.equal(
      (await req("POST", "/agendamentos", { cpf: "11122233344", paciente: "A", codigo_lote: "NAO", data: "2026-06-01" })).status,
      404,
    );
    assert.equal(
      (await req("POST", "/agendamentos", { cpf: "11122233344", paciente: "A", codigo_lote: "L1", data: "2026-06-11" })).status,
      422,
    );

    assert.equal(
      (await req("POST", "/agendamentos", { cpf: "11122233344", paciente: "A", codigo_lote: "L1", data: "2026-06-05" })).status,
      201,
    );
    // Sem doses disponíveis
    assert.equal(
      (await req("POST", "/agendamentos", { cpf: "55566677788", paciente: "B", codigo_lote: "L1", data: "2026-06-05" })).status,
      409,
    );
  });
});

test("mesmo CPF nao pode agendar mesma vacina duas vezes, mas pode vacina diferente", async () => {
  await comServidor(async (req) => {
    await req("POST", "/lotes", { codigo: "L1", vacina: "Influenza", doses_totais: 5, validade: "2026-12-31" });
    await req("POST", "/lotes", { codigo: "L2", vacina: "Influenza", doses_totais: 5, validade: "2026-12-31" });
    await req("POST", "/lotes", { codigo: "L3", vacina: "COVID-19", doses_totais: 5, validade: "2026-12-31" });

    assert.equal(
      (await req("POST", "/agendamentos", { cpf: "111.222.333-44", paciente: "Ana", codigo_lote: "L1", data: "2026-07-01" })).status,
      201,
    );
    // Mesmo CPF sem pontuação em outro lote da mesma vacina -> 409
    assert.equal(
      (await req("POST", "/agendamentos", { cpf: "11122233344", paciente: "Ana", codigo_lote: "L2", data: "2026-07-02" })).status,
      409,
    );
    // Mesmo CPF em vacina diferente -> 201
    assert.equal(
      (await req("POST", "/agendamentos", { cpf: "11122233344", paciente: "Ana", codigo_lote: "L3", data: "2026-07-02" })).status,
      201,
    );
  });
});

test("cancelamento devolve dose, impede duplo cancelamento e libera reagendamento", async () => {
  await comServidor(async (req) => {
    await req("POST", "/lotes", { codigo: "L1", vacina: "Sarampo", doses_totais: 1, validade: "2026-12-31" });
    const ag = await req("POST", "/agendamentos", { cpf: "99988877766", paciente: "Bia", codigo_lote: "L1", data: "2026-07-01" });
    const id = ag.body.id;

    const del1 = await req("DELETE", `/agendamentos/${id}`);
    assert.equal(del1.status, 200);
    assert.equal(del1.body.status, "cancelado");

    const del2 = await req("DELETE", `/agendamentos/${id}`);
    assert.equal(del2.status, 409);

    const lotes = await req("GET", "/lotes");
    assert.equal(lotes.body.lotes[0].doses_disponiveis, 1); // não devolveu 2 vezes!

    // Agora pode agendar novamente a mesma vacina
    const ag2 = await req("POST", "/agendamentos", { cpf: "99988877766", paciente: "Bia", codigo_lote: "L1", data: "2026-07-10" });
    assert.equal(ag2.status, 201);
  });
});

test("DELETE agendamento inexistente retorna 404", async () => {
  await comServidor(async (req) => {
    const r = await req("DELETE", "/agendamentos/INEXISTENTE");
    assert.equal(r.status, 404);
  });
});

test("GET /agendamentos filtra por cpf e status e rejeita status invalido", async () => {
  await comServidor(async (req) => {
    await req("POST", "/lotes", { codigo: "L1", vacina: "V1", doses_totais: 5, validade: "2026-12-31" });
    await req("POST", "/lotes", { codigo: "L2", vacina: "V2", doses_totais: 5, validade: "2026-12-31" });
    const a1 = await req("POST", "/agendamentos", { cpf: "11111111111", paciente: "P1", codigo_lote: "L1", data: "2026-07-01" });
    await req("POST", "/agendamentos", { cpf: "11111111111", paciente: "P1", codigo_lote: "L2", data: "2026-07-01" });
    await req("POST", "/agendamentos", { cpf: "22222222222", paciente: "P2", codigo_lote: "L1", data: "2026-07-01" });
    await req("DELETE", `/agendamentos/${a1.body.id}`);

    const porCpf = await req("GET", "/agendamentos?cpf=111.111.111-11&status=agendado");
    assert.equal(porCpf.status, 200);
    assert.equal(porCpf.body.agendamentos.length, 1);
    assert.equal(porCpf.body.agendamentos[0].codigo_lote, "L2");

    const invalido = await req("GET", "/agendamentos?status=concluido");
    assert.equal(invalido.status, 400);
  });
});

test("JSON malformado, rota desconhecida e metodo nao permitido", async () => {
  await comServidor(async (req) => {
    assert.equal((await req("POST", "/lotes", "{quebrado")).status, 400);
    assert.equal((await req("POST", "/agendamentos", "[]")).status, 400);
    assert.equal((await req("GET", "/rota-que-nao-existe")).status, 404);
    assert.equal((await req("POST", "/saude", {})).status, 405);
    assert.equal((await req("DELETE", "/lotes")).status, 405);
    assert.equal((await req("PUT", "/agendamentos")).status, 405);
  });
});

test("validacao de CPF e data em POST /agendamentos", async () => {
  await comServidor(async (req) => {
    await req("POST", "/lotes", { codigo: "L1", vacina: "V1", doses_totais: 5, validade: "2026-12-31" });
    assert.equal((await req("POST", "/agendamentos", { cpf: "12345", paciente: "P", codigo_lote: "L1", data: "2026-07-01" })).status, 400);
    assert.equal((await req("POST", "/agendamentos", { cpf: "1234567890a", paciente: "P", codigo_lote: "L1", data: "2026-07-01" })).status, 400);
    assert.equal((await req("POST", "/agendamentos", { cpf: "12345678901", paciente: "P", codigo_lote: "L1", data: "2026-04-31" })).status, 400);
  });
});

test("duas instancias de criarServidor mantem estado completamente isolado", async () => {
  await comServidor(async (req1) => {
    await req1("POST", "/lotes", { codigo: "UNICO", vacina: "V1", doses_totais: 10, validade: "2026-12-31" });
    await comServidor(async (req2) => {
      const lista = await req2("GET", "/lotes");
      assert.deepEqual(lista.body.lotes, []);
    });
  });
});

test("lista lotes em ordem lexicografica com maiusculas, minusculas e acentos", async () => {
  await comServidor(async (req) => {
    for (const codigo of ["Á", "a", "Z"]) {
      const r = await req("POST", "/lotes", { codigo, vacina: "V", doses_totais: 1, validade: "2028-02-29" });
      assert.equal(r.status, 201);
    }
    const r = await req("GET", "/lotes");
    assert.equal(r.status, 200);
    assert.deepEqual(r.body.lotes.map((l: { codigo: string }) => l.codigo), ["Z", "a", "Á"]);
  });
});
