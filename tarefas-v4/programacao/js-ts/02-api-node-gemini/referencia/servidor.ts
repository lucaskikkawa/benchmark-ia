import http from "node:http";

interface Lote {
  codigo: string;
  vacina: string;
  doses_totais: number;
  doses_disponiveis: number;
  validade: string;
}

interface Agendamento {
  id: string;
  cpf: string;
  paciente: string;
  codigo_lote: string;
  vacina: string;
  data: string;
  status: "agendado" | "cancelado";
}

const DATA_RE = /^(\d{4})-(\d{2})-(\d{2})$/;

function ehDataValida(texto: unknown): texto is string {
  if (typeof texto !== "string") return false;
  const m = DATA_RE.exec(texto);
  if (!m) return false;
  const ano = Number(m[1]);
  const mes = Number(m[2]);
  const dia = Number(m[3]);
  if (mes < 1 || mes > 12 || dia < 1 || dia > 31) return false;
  const dt = new Date(Date.UTC(ano, mes - 1, dia));
  return (
    dt.getUTCFullYear() === ano &&
    dt.getUTCMonth() === mes - 1 &&
    dt.getUTCDate() === dia
  );
}

function normalizarCpf(cpf: unknown): string | null {
  if (typeof cpf !== "string") return null;
  const limpo = cpf.replace(/[.-]/g, "");
  return /^\d{11}$/.test(limpo) ? limpo : null;
}

function stringNaoVazia(v: unknown): string | null {
  if (typeof v !== "string") return null;
  const t = v.trim();
  return t.length > 0 ? t : null;
}

function responderJson(res: http.ServerResponse, status: number, payload: unknown): void {
  const corpo = JSON.stringify(payload);
  res.writeHead(status, {
    "Content-Type": "application/json; charset=utf-8",
    "Content-Length": Buffer.byteLength(corpo),
  });
  res.end(corpo);
}

function lerCorpoJson(req: http.IncomingMessage): Promise<Record<string, unknown>> {
  return new Promise((resolve, reject) => {
    const chunks: Buffer[] = [];
    req.on("data", (chunk: Buffer) => chunks.push(chunk));
    req.on("end", () => {
      try {
        const bruto = Buffer.concat(chunks).toString("utf-8");
        const parsed: unknown = JSON.parse(bruto);
        if (parsed === null || typeof parsed !== "object" || Array.isArray(parsed)) {
          reject(new Error("Corpo JSON deve ser um objeto"));
          return;
        }
        resolve(parsed as Record<string, unknown>);
      } catch {
        reject(new Error("JSON malformado"));
      }
    });
    req.on("error", reject);
  });
}

export function criarServidor(): http.Server {
  const lotes = new Map<string, Lote>();
  const agendamentos: Agendamento[] = [];
  const agendamentosPorId = new Map<string, Agendamento>();
  let seqAgendamento = 0;

  return http.createServer(async (req, res) => {
    const metodo = req.method ?? "GET";
    const url = new URL(req.url ?? "/", "http://127.0.0.1");
    const caminho = url.pathname;

    if (caminho === "/saude") {
      if (metodo !== "GET") {
        responderJson(res, 405, { erro: "Método não permitido" });
        return;
      }
      responderJson(res, 200, { status: "ok" });
      return;
    }

    if (caminho === "/lotes") {
      if (metodo === "GET") {
        const filtroVacina = url.searchParams.get("vacina");
        const lista = Array.from(lotes.values())
          .filter((l) => filtroVacina === null || l.vacina === filtroVacina)
          .sort((a, b) => (a.codigo < b.codigo ? -1 : a.codigo > b.codigo ? 1 : 0))
          .map((l) => ({ ...l }));
        responderJson(res, 200, { lotes: lista });
        return;
      }
      if (metodo === "POST") {
        let corpo: Record<string, unknown>;
        try {
          corpo = await lerCorpoJson(req);
        } catch (e) {
          responderJson(res, 400, { erro: (e as Error).message });
          return;
        }
        const codigo = stringNaoVazia(corpo.codigo);
        const vacina = stringNaoVazia(corpo.vacina);
        const dosesTotais = corpo.doses_totais;
        const validade = corpo.validade;

        if (
          !codigo ||
          !vacina ||
          typeof dosesTotais !== "number" ||
          !Number.isInteger(dosesTotais) ||
          dosesTotais < 1 ||
          !ehDataValida(validade)
        ) {
          responderJson(res, 400, { erro: "Dados do lote inválidos" });
          return;
        }
        if (lotes.has(codigo)) {
          responderJson(res, 409, { erro: "Código de lote já cadastrado" });
          return;
        }
        const novo: Lote = {
          codigo,
          vacina,
          doses_totais: dosesTotais,
          doses_disponiveis: dosesTotais,
          validade,
        };
        lotes.set(codigo, novo);
        responderJson(res, 201, { ...novo });
        return;
      }
      responderJson(res, 405, { erro: "Método não permitido" });
      return;
    }

    if (caminho === "/agendamentos") {
      if (metodo === "GET") {
        const filtroCpfRaw = url.searchParams.get("cpf");
        const filtroCpf = filtroCpfRaw !== null ? filtroCpfRaw.replace(/[.-]/g, "") : null;
        const filtroStatus = url.searchParams.get("status");
        if (filtroStatus !== null && filtroStatus !== "agendado" && filtroStatus !== "cancelado") {
          responderJson(res, 400, { erro: "Status de filtro inválido" });
          return;
        }
        const lista = agendamentos
          .filter((a) => (filtroCpf === null || a.cpf === filtroCpf) && (filtroStatus === null || a.status === filtroStatus))
          .map((a) => ({ ...a }));
        responderJson(res, 200, { agendamentos: lista });
        return;
      }
      if (metodo === "POST") {
        let corpo: Record<string, unknown>;
        try {
          corpo = await lerCorpoJson(req);
        } catch (e) {
          responderJson(res, 400, { erro: (e as Error).message });
          return;
        }
        const cpf = normalizarCpf(corpo.cpf);
        const paciente = stringNaoVazia(corpo.paciente);
        const codigoLote = stringNaoVazia(corpo.codigo_lote);
        const data = corpo.data;

        if (!cpf || !paciente || !codigoLote || !ehDataValida(data)) {
          responderJson(res, 400, { erro: "Dados do agendamento inválidos" });
          return;
        }
        const lote = lotes.get(codigoLote);
        if (!lote) {
          responderJson(res, 404, { erro: "Lote não encontrado" });
          return;
        }
        if (data > lote.validade) {
          responderJson(res, 422, { erro: "Lote vencido para a data solicitada" });
          return;
        }
        if (lote.doses_disponiveis <= 0) {
          responderJson(res, 409, { erro: "Lote sem doses disponíveis" });
          return;
        }
        const duplicado = agendamentos.some(
          (a) => a.cpf === cpf && a.vacina === lote.vacina && a.status === "agendado",
        );
        if (duplicado) {
          responderJson(res, 409, { erro: "Paciente já possui agendamento ativo para esta vacina" });
          return;
        }

        lote.doses_disponiveis -= 1;
        seqAgendamento += 1;
        const ag: Agendamento = {
          id: `AG-${String(seqAgendamento).padStart(4, "0")}`,
          cpf,
          paciente,
          codigo_lote: lote.codigo,
          vacina: lote.vacina,
          data,
          status: "agendado",
        };
        agendamentos.push(ag);
        agendamentosPorId.set(ag.id, ag);
        responderJson(res, 201, { ...ag });
        return;
      }
      responderJson(res, 405, { erro: "Método não permitido" });
      return;
    }

    const matchDelete = /^\/agendamentos\/([^/]+)$/.exec(caminho);
    if (matchDelete) {
      if (metodo !== "DELETE") {
        responderJson(res, 405, { erro: "Método não permitido" });
        return;
      }
      const id = decodeURIComponent(matchDelete[1]);
      const ag = agendamentosPorId.get(id);
      if (!ag) {
        responderJson(res, 404, { erro: "Agendamento não encontrado" });
        return;
      }
      if (ag.status === "cancelado") {
        responderJson(res, 409, { erro: "Agendamento já está cancelado" });
        return;
      }
      ag.status = "cancelado";
      const lote = lotes.get(ag.codigo_lote);
      if (lote) {
        lote.doses_disponiveis += 1;
      }
      responderJson(res, 200, { ...ag });
      return;
    }

    responderJson(res, 404, { erro: "Rota não encontrada" });
  });
}
