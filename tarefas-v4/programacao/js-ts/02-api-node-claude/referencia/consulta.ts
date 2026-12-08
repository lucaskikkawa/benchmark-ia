// Filtros, ordenação e paginação de GET /livros (função pura).
import { ErroAcervo } from "./acervo.ts";
import type { Livro } from "./acervo.ts";

// Sem diferenciar maiúsculas nem acentos: NFD, tira as marcas combinantes, minúsculas.
const normalizar = (s: string) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
const comparar = (a: string | number, b: string | number) => (a < b ? -1 : a > b ? 1 : 0);

// empate sempre por id crescente; em -ano, ano null no fim
const ORDENS: Record<string, (a: Livro, b: Livro) => number> = {
  id: (a, b) => a.id - b.id,
  titulo: (a, b) => comparar(normalizar(a.titulo), normalizar(b.titulo)) || a.id - b.id,
  "-ano": (a, b) => Number(a.ano === null) - Number(b.ano === null) || comparar(b.ano ?? 0, a.ano ?? 0) || a.id - b.id,
};

// Inteiro positivo escrito só com dígitos; ausente -> padrão.
function inteiro(texto: string | null, padrao: number | null, maximo = Infinity): number | null {
  if (texto === null) return padrao;
  if (!/^[1-9]\d*$/.test(texto) || Number(texto) > maximo) throw new ErroAcervo(400, "parâmetro inválido");
  return Number(texto);
}

export function consultar(livros: Livro[], params: URLSearchParams): { total: number; itens: Livro[] } {
  const ordem = params.get("ordem") ?? "id";
  if (!Object.hasOwn(ORDENS, ordem)) throw new ErroAcervo(400, "ordem inválida");
  const disponivel = params.get("disponivel");
  if (disponivel !== null && disponivel !== "true" && disponivel !== "false") throw new ErroAcervo(400, "disponivel inválido");
  const limite = inteiro(params.get("limite"), null, 100);
  const pagina = inteiro(params.get("pagina"), 1) as number;
  const autor = params.get("autor");
  const filtrados = livros
    .filter((l) => autor === null || normalizar(l.autor).includes(normalizar(autor)))
    .filter((l) => disponivel === null || String(l.disponivel) === disponivel)
    .sort(ORDENS[ordem]);
  const itens = limite === null ? filtrados : filtrados.slice((pagina - 1) * limite, pagina * limite);
  return { total: filtrados.length, itens };
}
