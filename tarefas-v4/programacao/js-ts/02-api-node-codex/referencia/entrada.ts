import type { IncomingMessage } from 'node:http';

export interface Pedido {
    id: string;
    sku: string;
    quantidade: number;
}

export interface Alteracao {
    esperada: number;
    delta: number;
}

export function idValido(valor: string): boolean {
    return valor.length > 0 && !/[^A-Za-z0-9_-]/.test(valor);
}

function inteiro(valor: unknown): valor is number {
    return typeof valor === 'number' && Number.isSafeInteger(valor);
}

function objeto(valor: unknown): Record<string, unknown> | undefined {
    if (valor && typeof valor === 'object' && !Array.isArray(valor)) {
        return valor as Record<string, unknown>;
    }
}

export function interpretarPedido(valor: unknown): Pedido | undefined {
    const { id, sku, quantidade } = objeto(valor) ?? {};
    if (typeof id !== 'string' || !idValido(id)) return;
    if (typeof sku !== 'string' || !sku.trim()) return;
    if (!inteiro(quantidade) || quantidade <= 0) return;
    return { id, sku, quantidade };
}

export function interpretarAlteracao(valor: unknown): Alteracao | undefined {
    const { esperada, delta } = objeto(valor) ?? {};
    if (!inteiro(esperada) || esperada <= 0) return;
    if (!inteiro(delta) || delta === 0) return;
    return { esperada, delta };
}

export async function lerJson(requisicao: IncomingMessage): Promise<unknown> {
    const partes: Buffer[] = [];
    try {
        for await (const parte of requisicao) partes.push(parte);
        return JSON.parse(Buffer.concat(partes).toString('utf8'));
    } catch {
        return undefined;
    }
}
