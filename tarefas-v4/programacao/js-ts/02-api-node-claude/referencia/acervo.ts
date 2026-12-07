// Regras do domínio do acervo (síncrono, em memória): validação, duplicados, versões e empréstimos.
export type Livro = { id: number; titulo: string; autor: string; ano: number | null; disponivel: boolean; leitor: string | null };
type Registro = { id: number; titulo: string; autor: string; ano: number | null; leitor: string | null; versao: number };
export type Estado = { proximoId: number; livros: Registro[] };

export class ErroAcervo extends Error {
  status: number;
  constructor(status: number, mensagem: string) {
    super(mensagem);
    this.status = status;
  }
}

export type Acervo = {
  listar(): Livro[];
  obter(id: number): Livro;
  versao(id: number): number;
  criar(dados: unknown): Livro;
  atualizar(id: number, dados: unknown, ifMatch?: string): Livro;
  remover(id: number, ifMatch?: string): void;
  emprestar(id: number, dados: unknown): Livro;
  devolver(id: number): Livro;
  exportar(): Estado;
};

const MAX_EMPRESTIMOS_POR_LEITOR = 2;
const CAMPOS_EDITAVEIS = new Set(["titulo", "autor", "ano"]);

function objeto(dados: unknown): Record<string, unknown> {
  if (typeof dados !== "object" || dados === null || Array.isArray(dados)) throw new ErroAcervo(400, "corpo deve ser um objeto");
  return dados as Record<string, unknown>;
}

function texto(valor: unknown, campo: string): string {
  if (typeof valor !== "string" || valor.trim() === "") throw new ErroAcervo(400, `${campo} inválido`);
  return valor.trim();
}

function ano(valor: unknown): number | null {
  const v = valor ?? null;
  if (v !== null && !Number.isInteger(v)) throw new ErroAcervo(400, "ano inválido");
  return v as number | null;
}

const paraLivro = (r: Registro): Livro =>
  ({ id: r.id, titulo: r.titulo, autor: r.autor, ano: r.ano, disponivel: r.leitor === null, leitor: r.leitor });

export function criarAcervo(estado?: Estado): Acervo {
  const registros = new Map<number, Registro>((estado?.livros ?? []).map((r) => [r.id, { ...r }]));
  let proximoId = estado?.proximoId ?? 1;

  function buscar(id: number): Registro {
    const r = registros.get(id);
    if (!r) throw new ErroAcervo(404, "livro não encontrado");
    return r;
  }

  function conferirVersao(r: Registro, ifMatch?: string): void {
    if (ifMatch !== undefined && ifMatch !== `"${r.versao}"`) throw new ErroAcervo(412, "versão desatualizada");
  }

  function conferirDuplicado(titulo: string, autor: string, exceto?: number): void {
    const chave = (t: string, a: string) => `${t.toLowerCase()}\u0000${a.toLowerCase()}`;
    for (const r of registros.values()) {
      if (r.id !== exceto && chave(r.titulo, r.autor) === chave(titulo, autor)) throw new ErroAcervo(409, "livro já cadastrado");
    }
  }

  return {
    listar: () => [...registros.values()].sort((a, b) => a.id - b.id).map(paraLivro),
    obter: (id) => paraLivro(buscar(id)),
    versao: (id) => buscar(id).versao,

    criar(dados) {
      const corpo = objeto(dados);
      const titulo = texto(corpo.titulo, "titulo");
      const autor = texto(corpo.autor, "autor");
      const r: Registro = { id: proximoId, titulo, autor, ano: ano(corpo.ano), leitor: null, versao: 1 };
      conferirDuplicado(titulo, autor);
      proximoId++;
      registros.set(r.id, r);
      return paraLivro(r);
    },

    atualizar(id, dados, ifMatch) {
      const r = buscar(id);
      conferirVersao(r, ifMatch);
      const corpo = objeto(dados);
      const campos = Object.keys(corpo);
      if (campos.length === 0 || campos.some((c) => !CAMPOS_EDITAVEIS.has(c))) throw new ErroAcervo(400, "campos inválidos");
      const titulo = "titulo" in corpo ? texto(corpo.titulo, "titulo") : r.titulo;
      const autor = "autor" in corpo ? texto(corpo.autor, "autor") : r.autor;
      const novoAno = "ano" in corpo ? ano(corpo.ano) : r.ano;
      conferirDuplicado(titulo, autor, id);
      Object.assign(r, { titulo, autor, ano: novoAno, versao: r.versao + 1 });
      return paraLivro(r);
    },

    remover(id, ifMatch) {
      const r = buscar(id);
      conferirVersao(r, ifMatch);
      if (r.leitor !== null) throw new ErroAcervo(409, "livro emprestado");
      registros.delete(id);
    },

    emprestar(id, dados) {
      const r = buscar(id);
      const leitor = texto(objeto(dados).leitor, "leitor");
      if (r.leitor !== null) throw new ErroAcervo(409, "livro já emprestado");
      const doLeitor = [...registros.values()].filter((o) => o.leitor?.toLowerCase() === leitor.toLowerCase()).length;
      if (doLeitor >= MAX_EMPRESTIMOS_POR_LEITOR) throw new ErroAcervo(409, "limite de empréstimos do leitor");
      Object.assign(r, { leitor, versao: r.versao + 1 });
      return paraLivro(r);
    },

    devolver(id) {
      const r = buscar(id);
      if (r.leitor === null) throw new ErroAcervo(409, "livro não está emprestado");
      Object.assign(r, { leitor: null, versao: r.versao + 1 });
      return paraLivro(r);
    },

    exportar: () => ({ proximoId, livros: [...registros.values()].sort((a, b) => a.id - b.id).map((r) => ({ ...r })) }),
  };
}
