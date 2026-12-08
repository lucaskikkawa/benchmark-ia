import type { Alteracao, Pedido } from './entrada.ts';

export type Conflito =
    | 'duplicado'
    | 'ausente'
    | 'divergente'
    | 'limite';

export type Resultado =
    | { sucesso: true; pedido: Pedido }
    | { sucesso: false; motivo: Conflito };

function sucesso(pedido: Pedido): Resultado {
    return { sucesso: true, pedido: { ...pedido } };
}

function falha(motivo: Conflito): Resultado {
    return { sucesso: false, motivo };
}

export class Registro {
    private readonly pedidos = new Map<string, Pedido>();

    criar(pedido: Pedido): Resultado {
        if (this.pedidos.has(pedido.id)) return falha('duplicado');

        this.pedidos.set(pedido.id, { ...pedido });
        return sucesso(pedido);
    }

    buscar(id: string): Resultado {
        const atual = this.pedidos.get(id);
        return atual ? sucesso(atual) : falha('ausente');
    }

    alterar(id: string, { esperada, delta }: Alteracao): Resultado {
        const atual = this.pedidos.get(id);
        if (!atual) return falha('ausente');
        if (atual.quantidade !== esperada) return falha('divergente');

        const quantidade = atual.quantidade + delta;
        if (quantidade < 0 || !Number.isSafeInteger(quantidade)) {
            return falha('limite');
        }

        const pedido = { ...atual, quantidade };
        if (quantidade === 0) {
            this.pedidos.delete(id);
        } else {
            this.pedidos.set(id, pedido);
        }
        return sucesso(pedido);
    }

    ativos(): Pedido[] {
        return Array.from(this.pedidos.values(), pedido => ({ ...pedido }));
    }
}
