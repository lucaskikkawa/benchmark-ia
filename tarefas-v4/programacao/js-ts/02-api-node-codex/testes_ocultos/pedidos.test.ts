import assert from 'node:assert/strict';
import { once } from 'node:events';
import { request } from 'node:http';
import type { IncomingHttpHeaders } from 'node:http';
import { setImmediate } from 'node:timers/promises';
import { test } from 'node:test';
import type { TestContext } from 'node:test';

import { criarServidor } from '../pedidos.ts';

type Resposta = { status: number; dados: unknown; headers: IncomingHttpHeaders };

async function cliente(t: TestContext) {
    const servidor = criarServidor();
    assert.equal(servidor.listening, false);
    t.after(() => new Promise<void>((resolve, reject) => {
        servidor.close((erro) => erro ? reject(erro) : resolve());
    }));
    servidor.listen(0, '127.0.0.1');
    await once(servidor, 'listening');
    const endereco = servidor.address();
    assert.ok(endereco && typeof endereco === 'object');

    return (metodo: string, path: string, ...partes: Buffer[]): Promise<Resposta> =>
        new Promise((resolve, reject) => {
            const req = request({
                hostname: '127.0.0.1', port: endereco.port, path, method: metodo,
                agent: false, headers: { 'Content-Type': 'application/json' },
            }, (res) => {
                const buffers: Buffer[] = [];
                res.on('error', reject);
                res.on('data', (parte) => buffers.push(parte));
                res.on('end', () => {
                    try {
                        assert.match(String(res.headers['content-type']), /^application\/json(?:;|$)/i);
                        resolve({
                            status: res.statusCode!, headers: res.headers,
                            dados: JSON.parse(Buffer.concat(buffers).toString('utf8')),
                        });
                    } catch (erro) {
                        reject(erro);
                    }
                });
            });
            req.on('error', reject);
            void (async () => {
                for (const parte of partes) {
                    req.write(parte);
                    await setImmediate();
                }
                req.end();
            })().catch(reject);
        });
}

const pedido = { id: 'pedido-1_A', sku: 'CAFÉ', quantidade: 2 };
const json = (valor: unknown) => Buffer.from(JSON.stringify(valor));

test('cria e recupera pedido', async (t) => {
    const http = await cliente(t);
    const criado = await http('POST', '/pedidos', json({ ...pedido, extra: 9 }));
    assert.equal(criado.status, 201);
    assert.deepEqual(criado.dados, pedido);
    const obtido = await http('GET', '/pedidos/pedido-1_A');
    assert.equal(obtido.status, 200);
    assert.deepEqual(obtido.dados, pedido);
});

test('lê corpo em partes inclusive UTF-8 dividido', async (t) => {
    const http = await cliente(t);
    const corpo = json(pedido);
    const posicao = corpo.indexOf(Buffer.from('É'));
    const r = await http('POST', '/pedidos', corpo.subarray(0, posicao + 1), corpo.subarray(posicao + 1));
    assert.equal(r.status, 201);
    assert.deepEqual(r.dados, pedido);
});

test('duplicata não sobrescreve pedido anterior', async (t) => {
    const http = await cliente(t);
    await http('POST', '/pedidos', json(pedido));
    const duplicado = await http('POST', '/pedidos', json({ ...pedido, quantidade: 99 }));
    assert.equal(duplicado.status, 409);
    assert.deepEqual(duplicado.dados, { erro: 'id duplicado' });
    assert.deepEqual((await http('GET', '/pedidos/pedido-1_A')).dados, pedido);
});

test('duas criações concorrentes do mesmo id têm um único sucesso', async (t) => {
    const http = await cliente(t);
    const resultados = await Promise.all([
        http('POST', '/pedidos', json(pedido)),
        http('POST', '/pedidos', json({ ...pedido, quantidade: 9 })),
    ]);
    assert.deepEqual(resultados.map((r) => r.status).sort(), [201, 409]);
    assert.deepEqual((await http('GET', '/pedidos/pedido-1_A')).dados, resultados.find((r) => r.status === 201)!.dados);
});

test('rejeita corpo ausente, malformado ou não objeto', async (t) => {
    const http = await cliente(t);
    for (const corpo of ['', '{', 'null', '[]', '42']) {
        const r = await http('POST', '/pedidos', Buffer.from(corpo));
        assert.equal(r.status, 400);
        assert.deepEqual(r.dados, { erro: 'pedido invalido' });
    }
});

test('rejeita campos inválidos sem cadastrar o id', async (t) => {
    const http = await cliente(t);
    for (const campos of [
        { id: '' }, { id: 'pedido 1' }, { sku: '\t  ' }, { sku: null }, { quantidade: '1' },
        { quantidade: 0 }, { quantidade: -1 }, { quantidade: 1.25 }, { quantidade: 2**53 },
    ]) {
        assert.equal((await http('POST', '/pedidos', json({ ...pedido, ...campos }))).status, 400);
    }
    assert.equal((await http('GET', '/pedidos/pedido-1_A')).status, 404);
});

test('responde 404 para id ausente e para rota externa', async (t) => {
    const http = await cliente(t);
    for (const path of ['/pedidos/ausente', '/pedidos/ausente/sub', '/outra', '/pedidos/']) {
        const r = await http('GET', path);
        assert.equal(r.status, 404);
        assert.deepEqual(r.dados, { erro: 'nao encontrado' });
    }
});

test('responde 405 com Allow conforme a rota', async (t) => {
    const http = await cliente(t);
    for (const [metodo, path, allow] of [['GET', '/pedidos', 'POST'], ['POST', '/pedidos/ausente', 'GET']]) {
        const r = await http(metodo, path);
        assert.equal(r.status, 405);
        assert.equal(r.headers.allow, allow);
        assert.deepEqual(r.dados, { erro: 'metodo nao permitido' });
    }
});

test('ignora query e preserva o sku recebido', async (t) => {
    const http = await cliente(t);
    const dados = { ...pedido, sku: ' CAFÉ ', quantidade: Number.MAX_SAFE_INTEGER };
    assert.equal((await http('POST', '/pedidos?canal=site', json(dados))).status, 201);
    assert.deepEqual((await http('GET', '/pedidos/pedido-1_A?canal=site')).dados, dados);
});

test('instâncias do servidor mantêm estados isolados', async (t) => {
    const a = await cliente(t);
    const b = await cliente(t);
    await a('POST', '/pedidos', json(pedido));
    assert.equal((await b('GET', '/pedidos/pedido-1_A')).status, 404);
});
