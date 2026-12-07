// Regras do domínio do acervo (síncrono, em memória). Ver enunciado.md.
export type Livro = { id: number; titulo: string; autor: string; ano: number | null; disponivel: boolean; leitor: string | null };
export type Estado = {
  proximoId: number;
  livros: { id: number; titulo: string; autor: string; ano: number | null; leitor: string | null; versao: number }[];
};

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

export function criarAcervo(estado?: Estado): Acervo {
  throw new Error("não implementado");
}
