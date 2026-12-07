// Camada HTTP: roteia, converte corpo/cabeçalhos para o acervo e persiste antes de responder.
import { createServer } from "node:http";
import type { IncomingMessage, Server, ServerResponse } from "node:http";
import { criarAcervo, ErroAcervo } from "./acervo.ts";
import type { Acervo, Livro } from "./acervo.ts";
import { criarArmazem } from "./armazem.ts";
import { consultar } from "./consulta.ts";

function enviar(res: ServerResponse, status: number, corpo?: unknown, cabecalhos: Record<string, string> = {}): void {
  if (corpo === undefined) {
    res.writeHead(status, cabecalhos).end();
    return;
  }
  res.writeHead(status, { "Content-Type": "application/json; charset=utf-8", ...cabecalhos });
  res.end(JSON.stringify(corpo));
}

// Corpo JSON; inválido vira `undefined`, que o acervo rejeita com 400 depois das checagens de 404/412.
async function lerCorpo(req: IncomingMessage): Promise<unknown> {
  const partes: Buffer[] = [];
  for await (const parte of req) partes.push(parte as Buffer);
  try {
    return JSON.parse(Buffer.concat(partes).toString("utf8"));
  } catch {
    return undefined;
  }
}

const idDe = (texto: string) => (/^[1-9]\d*$/.test(texto) ? Number(texto) : 0); // 0 nunca existe -> 404

export async function criarServidor(opcoes: { arquivo?: string } = {}): Promise<Server> {
  const armazem = opcoes.arquivo === undefined ? null : criarArmazem(opcoes.arquivo);
  const acervo: Acervo = criarAcervo((await armazem?.carregar()) ?? undefined);

  const persistir = async () => { if (armazem) await armazem.salvar(acervo.exportar()); };
  const enviarLivro = (res: ServerResponse, status: number, livro: Livro, extra: Record<string, string> = {}) =>
    enviar(res, status, livro, { ETag: `"${acervo.versao(livro.id)}"`, ...extra });
  const ifMatch = (req: IncomingMessage) => req.headers["if-match"];

  async function rotear(req: IncomingMessage, res: ServerResponse): Promise<void> {
    const url = new URL(req.url ?? "/", "http://localhost");
    const partes = url.pathname.split("/").filter(Boolean);
    const metodo = req.method ?? "GET";
    if (partes[0] !== "livros" || partes.length > 3 || (partes.length === 3 && partes[2] !== "emprestimo")) {
      throw new ErroAcervo(404, "rota não encontrada");
    }

    if (partes.length === 1) {
      if (metodo === "GET") {
        const { total, itens } = consultar(acervo.listar(), url.searchParams);
        return enviar(res, 200, itens, { "X-Total-Count": String(total) });
      }
      if (metodo === "POST") {
        const livro = acervo.criar(await lerCorpo(req));
        await persistir();
        return enviarLivro(res, 201, livro, { Location: `/livros/${livro.id}` });
      }
    } else if (partes.length === 2) {
      const id = idDe(partes[1]);
      if (metodo === "GET") return enviarLivro(res, 200, acervo.obter(id));
      if (metodo === "PATCH") {
        const livro = acervo.atualizar(id, await lerCorpo(req), ifMatch(req));
        await persistir();
        return enviarLivro(res, 200, livro);
      }
      if (metodo === "DELETE") {
        acervo.remover(id, ifMatch(req));
        await persistir();
        return enviar(res, 204);
      }
    } else {
      const id = idDe(partes[1]);
      if (metodo === "POST") {
        const livro = acervo.emprestar(id, await lerCorpo(req));
        await persistir();
        return enviarLivro(res, 200, livro);
      }
      if (metodo === "DELETE") {
        const livro = acervo.devolver(id);
        await persistir();
        return enviarLivro(res, 200, livro);
      }
    }
    throw new ErroAcervo(405, "método não suportado");
  }

  return createServer((req, res) => {
    rotear(req, res).catch((erro: unknown) => {
      const status = erro instanceof ErroAcervo ? erro.status : 500;
      const mensagem = erro instanceof Error ? erro.message : "erro interno";
      if (!res.headersSent) enviar(res, status, { erro: mensagem });
    });
  });
}
