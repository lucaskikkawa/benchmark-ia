import { createServer } from 'node:http';
import type { IncomingMessage, ServerResponse } from 'node:http';

type Pedido = { id: string; sku: string; quantidade: number };

function responder(resposta: ServerResponse, status: number, corpo: object, allow?: string) {
    resposta.statusCode = status;
    resposta.setHeader('Content-Type', 'application/json; charset=utf-8');
    if (allow) resposta.setHeader('Allow', allow);
    resposta.end(JSON.stringify(corpo));
}

async function lerPedido(requisicao: IncomingMessage): Promise<Pedido | undefined> {
    const partes: Buffer[] = [];
    for await (const parte of requisicao) partes.push(parte);

    const dados: unknown = JSON.parse(Buffer.concat(partes).toString('utf8'));
    if (!dados || typeof dados !== 'object' || Array.isArray(dados)) return;
    const { id, sku, quantidade } = dados as Record<string, unknown>;
    if (typeof id !== 'string' || !/^[A-Za-z0-9_-]+$/.test(id)) return;
    if (typeof sku !== 'string' || !sku.trim()) return;
    if (typeof quantidade !== 'number' || !Number.isSafeInteger(quantidade) || quantidade <= 0) return;
    return { id, sku, quantidade };
}

export function criarServidor() {
    const pedidos = new Map<string, Pedido>();

    return createServer(async (requisicao, resposta) => {
        const caminho = requisicao.url?.split('?', 1)[0];
        const item = /^\/pedidos\/([A-Za-z0-9_-]+)$/.exec(caminho ?? '');
        if (caminho !== '/pedidos' && !item) {
            return responder(resposta, 404, { erro: 'nao encontrado' });
        }

        const permitido = item ? 'GET' : 'POST';
        if (requisicao.method !== permitido) {
            return responder(resposta, 405, { erro: 'metodo nao permitido' }, permitido);
        }
        if (item) {
            const pedido = pedidos.get(item[1]);
            return pedido
                ? responder(resposta, 200, pedido)
                : responder(resposta, 404, { erro: 'nao encontrado' });
        }

        const pedido = await lerPedido(requisicao).catch(() => undefined);
        if (!pedido) return responder(resposta, 400, { erro: 'pedido invalido' });
        if (pedidos.has(pedido.id)) return responder(resposta, 409, { erro: 'id duplicado' });
        pedidos.set(pedido.id, pedido);
        return responder(resposta, 201, pedido);
    });
}
