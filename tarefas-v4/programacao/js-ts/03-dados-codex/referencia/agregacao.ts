import type { Versao } from './entrada.ts';

export type Resumo = {
    canal: string;
    pedidos: number;
    centavos: number;
};

export type Pagina = {
    canais: Resumo[];
    totalCanais: number;
    proximo: string | null;
};

function comparar(a: Resumo, b: Resumo): number {
    return b.centavos - a.centavos
        || b.pedidos - a.pedidos
        || (a.canal < b.canal ? -1 : a.canal > b.canal ? 1 : 0);
}

export function agregar(vigentes: readonly Versao[]): Resumo[] {
    const grupos = new Map<string, Resumo>();
    for (const registro of vigentes) {
        if (registro.estado !== 'pago') continue;

        const canal = registro.canal.normalize('NFC');
        let resumo = grupos.get(canal);
        if (resumo === undefined) {
            resumo = { canal, pedidos: 0, centavos: 0 };
            grupos.set(canal, resumo);
        }

        resumo.pedidos++;
        resumo.centavos += registro.centavos - (registro.estorno ?? 0);
    }

    return [...grupos.values()].sort(comparar);
}

export function filtrarMinimo(grupos: readonly Resumo[], minPedidos: number): Resumo[] {
    return grupos.filter(grupo => grupo.pedidos >= minPedidos);
}

export function paginar(
    grupos: readonly Resumo[],
    minPedidos = 1,
    limite?: number,
    depois?: string,
): Pagina {
    const filtrados = filtrarMinimo(grupos, minPedidos);
    let inicio = 0;

    if (depois !== undefined) {
        const indice = filtrados.findIndex(grupo => grupo.canal === depois);
        if (indice < 0) throw new RangeError('cursor inválido');
        inicio = indice + 1;
    }

    const fim = limite === undefined ? filtrados.length : Math.min(filtrados.length, inicio + limite);
    const canais = filtrados.slice(inicio, fim).map(grupo => ({ ...grupo }));
    const proximo = canais.length > 0 && fim < filtrados.length ? canais.at(-1)!.canal : null;

    return {
        canais,
        totalCanais: filtrados.length,
        proximo,
    };
}


export type Mudanca = {
    canal: string;
    deltaPedidos: number;
    deltaCentavos: number;
};

export function compararGrupos(
    antes: readonly Resumo[],
    depois: readonly Resumo[],
    minPedidos = 1,
): Mudanca[] {
    const anteriores = new Map(antes.map(grupo => [grupo.canal, grupo]));
    const atuais = new Map(depois.map(grupo => [grupo.canal, grupo]));
    const canais = new Set([...anteriores.keys(), ...atuais.keys()]);
    const mudancas: Mudanca[] = [];

    for (const canal of canais) {
        const anterior = anteriores.get(canal);
        const atual = atuais.get(canal);
        const pedidosAntes = anterior?.pedidos ?? 0;
        const pedidosDepois = atual?.pedidos ?? 0;
        if (Math.max(pedidosAntes, pedidosDepois) < minPedidos) continue;

        const deltaPedidos = pedidosDepois - pedidosAntes;
        const deltaCentavos = (atual?.centavos ?? 0) - (anterior?.centavos ?? 0);
        if (deltaPedidos !== 0 || deltaCentavos !== 0) {
            mudancas.push({ canal, deltaPedidos, deltaCentavos });
        }
    }

    return mudancas.sort((a, b) =>
        Math.abs(b.deltaCentavos) - Math.abs(a.deltaCentavos)
        || Math.abs(b.deltaPedidos) - Math.abs(a.deltaPedidos)
        || (a.canal < b.canal ? -1 : a.canal > b.canal ? 1 : 0));
}
