import http from "node:http";
import {
  ErroDominio, normalizarTexto, parseIfMatch, validarFiltrosLotes,
  validarNovoAgendamento, validarNovoLote, validarPatchAgendamento, type CodigoErro,
} from "./validacao.ts";
import { criarServico, type ServicoVacinacao } from "./servico.ts";

const STATUS_ERRO: Record<CodigoErro, number> = { VALIDACAO: 400, NAO_ENCONTRADO: 404, CONFLITO: 409, PRECONDICAO: 412, REGRA_NEGOCIO: 422 };
const cabecalho = (v: string | string[] | undefined): string | undefined => (Array.isArray(v) ? v[0] : v);

export function erroParaStatus(erro: unknown): { status: number; mensagem: string } {
  return erro instanceof ErroDominio ? { status: STATUS_ERRO[erro.codigo], mensagem: erro.message } : { status: 500, mensagem: "Erro interno" };
}

function responderJson(res: http.ServerResponse, status: number, dados: unknown, etag?: string): void {
  const corpo = JSON.stringify(dados);
  res.writeHead(status, { "Content-Type": "application/json; charset=utf-8", "Content-Length": Buffer.byteLength(corpo), ...(etag ? { ETag: etag } : {}) });
  res.end(corpo);
}

async function lerJson(req: http.IncomingMessage): Promise<unknown> {
  const chunks: Buffer[] = [];
  for await (const c of req) chunks.push(typeof c === "string" ? Buffer.from(c) : c);
  try { return JSON.parse(Buffer.concat(chunks).toString("utf-8")); }
  catch { throw new ErroDominio("VALIDACAO", "JSON malformado"); }
}

function decodificarId(bruto: string): string {
  try { return decodeURIComponent(bruto); }
  catch { throw new ErroDominio("VALIDACAO", "Identificador inválido"); }
}

export function criarServidor(servico: ServicoVacinacao = criarServico()): http.Server {
  return http.createServer(async (req, res) => {
    const metodo = req.method ?? "GET", url = new URL(req.url ?? "/", "http://127.0.0.1"), caminho = url.pathname;
    const ifMatch = () => parseIfMatch(cabecalho(req.headers["if-match"]));
    const responderAg = (status: number, ag: { versao: number }) => responderJson(res, status, ag, `"v${ag.versao}"`);
    const erro405 = () => responderJson(res, 405, { erro: "Método não permitido" });
    try {
      if (caminho === "/resumo") return metodo === "GET" ? responderJson(res, 200, { vacinas: servico.resumo() }) : erro405();
      if (caminho === "/lotes") {
        if (metodo === "GET") return responderJson(res, 200, { lotes: servico.listarLotes(validarFiltrosLotes(url.searchParams)) });
        if (metodo === "POST") return responderJson(res, 201, servico.cadastrarLote(validarNovoLote(await lerJson(req))));
        return erro405();
      }
      if (caminho === "/agendamentos") {
        if (metodo !== "POST") return erro405();
        const idem = cabecalho(req.headers["idempotency-key"]);
        const corpo = validarNovoAgendamento(await lerJson(req));
        const { criado, agendamento } = servico.criarAgendamento(corpo, idem !== undefined ? normalizarTexto(idem) : undefined);
        return responderAg(criado ? 201 : 200, agendamento);
      }
      const mConcluir = /^\/agendamentos\/([^/]+)\/concluir$/.exec(caminho);
      if (mConcluir) return metodo === "POST" ? responderAg(200, servico.concluir(decodificarId(mConcluir[1]), ifMatch())) : erro405();
      const mItem = /^\/agendamentos\/([^/]+)$/.exec(caminho);
      if (mItem) {
        const id = decodificarId(mItem[1]);
        if (metodo === "GET") return responderAg(200, servico.obterAgendamento(id));
        if (metodo === "DELETE") return responderAg(200, servico.cancelar(id, ifMatch()));
        if (metodo === "PATCH") return responderAg(200, servico.reagendar(id, validarPatchAgendamento(await lerJson(req)), ifMatch()));
        return erro405();
      }
      responderJson(res, 404, { erro: "Rota não encontrada" });
    } catch (erro) {
      const { status, mensagem } = erroParaStatus(erro);
      responderJson(res, status, { erro: mensagem });
    }
  });
}
