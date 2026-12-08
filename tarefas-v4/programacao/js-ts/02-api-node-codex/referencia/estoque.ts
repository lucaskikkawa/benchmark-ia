import type { Pedido } from './entrada.ts';

export interface Consulta {
    sku: string | null;
    depois: string | null;
    limite: number;
}

export interface Pagina {
    itens: Pedido[];
    total: number;
    proximo: string | null;
}

export function lerConsulta(query: URLSearchParams): Consulta | undefined {
    const campos = new Set(['sku', 'depois', 'limite']);
    for (const nome of query.keys()) {
        if (!campos.has(nome) || query.getAll(nome).length > 1) {
            return undefined;
        }
    }

    const sku = query.get('sku');
    if (sku !== null && !sku.trim()) return undefined;

    const depois = query.get('depois');
    if (depois !== null && (!depois || /[^A-Za-z0-9_-]/.test(depois))) {
        return undefined;
    }

    const valor = query.get('limite');
    if (valor !== null && (!valor || /[^0-9]/.test(valor))) return undefined;
    const limite = valor === null ? 20 : Number(valor);
    if (limite < 1 || limite > 100) return undefined;

    return { sku, depois, limite };
}

export function paginar(ativos: readonly Pedido[], consulta: Consulta): Pagina {
    const filtrados = ativos.filter(pedido => consulta.sku === null || pedido.sku === consulta.sku);
    const ordenados = filtrados.filter(pedido => consulta.depois === null || pedido.id > consulta.depois);
    ordenados.sort((a, b) => a.id < b.id ? -1 : a.id > b.id ? 1 : 0);

    const itens = ordenados.slice(0, consulta.limite).map(pedido => ({ ...pedido }));
    const proximo = ordenados.length > itens.length ? itens[itens.length - 1].id : null;

    return {
        itens,
        total: filtrados.length,
        proximo,
    };
}
