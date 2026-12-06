// API HTTP do acervo de uma biblioteca (dados em memória, um acervo por servidor).
import { createServer } from "node:http";
import type { IncomingMessage, Server, ServerResponse } from "node:http";

interface Livro {
  id: number;
  titulo: string;
  autor: string;
  ano: number | null;
  disponivel: boolean;
  leitor: string | null;
}

class ErroHttp extends Error {
  status: number;
  constructor(status: number, mensagem: string) {
    super(mensagem);
    this.status = status;
  }
}

function enviar(res: ServerResponse, status: number, corpo?: unknown, cabecalhos: Record<string, string> = {}): void {
  if (corpo === undefined) {
    res.writeHead(status, cabecalhos).end();
    return;
  }
  res.writeHead(status, { "Content-Type": "application/json; charset=utf-8", ...cabecalhos });
  res.end(JSON.stringify(corpo));
}

async function lerJson(req: IncomingMessage): Promise<Record<string, unknown>> {
  const partes: Buffer[] = [];
  for await (const parte of req) partes.push(parte as Buffer);
  let dados: unknown;
  try {
    dados = JSON.parse(Buffer.concat(partes).toString("utf8"));
  } catch {
    throw new ErroHttp(400, "JSON inválido");
  }
  if (typeof dados !== "object" || dados === null || Array.isArray(dados)) throw new ErroHttp(400, "corpo deve ser um objeto");
  return dados as Record<string, unknown>;
}

function textoObrigatorio(valor: unknown, campo: string): string {
  if (typeof valor !== "string" || valor.trim() === "") throw new ErroHttp(400, `${campo} inválido`);
  return valor.trim();
}

export function criarServidor(): Server {
  const livros = new Map<number, Livro>();
  let proximoId = 1;

  function buscar(idTexto: string): Livro {
    const livro = /^[1-9]\d*$/.test(idTexto) ? livros.get(Number(idTexto)) : undefined;
    if (!livro) throw new ErroHttp(404, "livro não encontrado");
    return livro;
  }

  async function rotear(req: IncomingMessage, res: ServerResponse): Promise<void> {
    const url = new URL(req.url ?? "/", "http://localhost");
    const partes = url.pathname.split("/").filter(Boolean);
    const metodo = req.method ?? "GET";

    if (partes.length === 1 && partes[0] === "livros") {
      if (metodo === "GET") {
        const autor = url.searchParams.get("autor")?.toLowerCase();
        const disponivel = url.searchParams.get("disponivel");
        const lista = [...livros.values()]
          .filter((l) => autor === undefined || l.autor.toLowerCase().includes(autor))
          .filter((l) => disponivel === null || String(l.disponivel) === disponivel)
          .sort((a, b) => a.id - b.id);
        return enviar(res, 200, lista);
      }
      if (metodo === "POST") {
        const corpo = await lerJson(req);
        const titulo = textoObrigatorio(corpo.titulo, "titulo");
        const autor = textoObrigatorio(corpo.autor, "autor");
        const ano = corpo.ano ?? null;
        if (ano !== null && !Number.isInteger(ano)) throw new ErroHttp(400, "ano inválido");
        const livro: Livro = { id: proximoId++, titulo, autor, ano: ano as number | null, disponivel: true, leitor: null };
        livros.set(livro.id, livro);
        return enviar(res, 201, livro, { Location: `/livros/${livro.id}` });
      }
      throw new ErroHttp(405, "método não suportado");
    }

    if (partes.length === 2 && partes[0] === "livros") {
      if (metodo === "GET") return enviar(res, 200, buscar(partes[1]));
      if (metodo === "DELETE") {
        const livro = buscar(partes[1]);
        if (!livro.disponivel) throw new ErroHttp(409, "livro emprestado");
        livros.delete(livro.id);
        return enviar(res, 204);
      }
      throw new ErroHttp(405, "método não suportado");
    }

    if (partes.length === 3 && partes[0] === "livros" && partes[2] === "emprestimo") {
      if (metodo === "POST") {
        const livro = buscar(partes[1]);
        const leitor = textoObrigatorio((await lerJson(req)).leitor, "leitor");
        if (!livro.disponivel) throw new ErroHttp(409, "livro já emprestado");
        livro.disponivel = false;
        livro.leitor = leitor;
        return enviar(res, 200, livro);
      }
      if (metodo === "DELETE") {
        const livro = buscar(partes[1]);
        if (livro.disponivel) throw new ErroHttp(409, "livro não está emprestado");
        livro.disponivel = true;
        livro.leitor = null;
        return enviar(res, 200, livro);
      }
      throw new ErroHttp(405, "método não suportado");
    }

    throw new ErroHttp(404, "rota não encontrada");
  }

  return createServer((req, res) => {
    rotear(req, res).catch((erro: unknown) => {
      const status = erro instanceof ErroHttp ? erro.status : 500;
      const mensagem = erro instanceof Error ? erro.message : "erro interno";
      if (!res.headersSent) enviar(res, status, { erro: mensagem });
    });
  });
}
