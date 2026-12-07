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

test('integracao: cria e recupera pedido', async (t) => {
    const http = await cliente(t);
    const criado = await http('POST', '/pedidos', json({ ...pedido, extra: 9 }));
    assert.equal(criado.status, 201);
    assert.deepEqual(criado.dados, pedido);
    const obtido = await http('GET', '/pedidos/pedido-1_A');
    assert.equal(obtido.status, 200);
    assert.deepEqual(obtido.dados, pedido);
});

test('integracao: lê corpo em partes inclusive UTF-8 dividido', async (t) => {
    const http = await cliente(t);
    const corpo = json(pedido);
    const posicao = corpo.indexOf(Buffer.from('É'));
    const r = await http('POST', '/pedidos', corpo.subarray(0, posicao + 1), corpo.subarray(posicao + 1));
    assert.equal(r.status, 201);
    assert.deepEqual(r.dados, pedido);
});

test('integracao: rejeita corpo ausente, malformado ou não objeto', async (t) => {
    const http = await cliente(t);
    for (const corpo of ['', '{', 'null', '[]', '42']) {
        const r = await http('POST', '/pedidos', Buffer.from(corpo));
        assert.equal(r.status, 400);
        assert.deepEqual(r.dados, { erro: 'pedido invalido' });
    }
});

test('integracao: responde 405 com Allow conforme a rota', async (t) => {
    const http = await cliente(t);
    for (const [metodo, path, allow] of [['GET', '/pedidos', 'POST'], ['POST', '/pedidos/ausente', 'GET, PATCH']]) {
        const r = await http(metodo, path);
        assert.equal(r.status, 405);
        assert.equal(r.headers.allow, allow);
        assert.deepEqual(r.dados, { erro: 'metodo nao permitido' });
    }
});

test('integracao: instâncias do servidor mantêm estados isolados', async (t) => {
    const a = await cliente(t);
    const b = await cliente(t);
    await a('POST', '/pedidos', json(pedido));
    assert.equal((await b('GET', '/pedidos/pedido-1_A')).status, 404);
});

const rota = '/pedidos/pedido-1_A';

test('integracao: PATCH valida corpo antes de buscar e rejeita delta zero', async (t) => {
    const http = await cliente(t);
    for (const dados of [null, { esperada: 2, delta: 0 }, { esperada: '2', delta: -1 },
                         { esperada: 0, delta: 1 }, { esperada: 2, delta: 2**53 }]) {
        const r = await http('PATCH', rota, json(dados));
        assert.equal(r.status, 400);
        assert.deepEqual(r.dados, { erro: 'alteracao invalida' });
    }
    assert.equal((await http('PATCH', rota, json({ esperada: 2, delta: -1 }))).status, 404);
});

test('integracao: comparação precede faixa e erros não gravam', async (t) => {
    const http = await cliente(t);
    await http('POST', '/pedidos', json(pedido));
    for (const [esperada, status, erro] of [[3, 409, 'quantidade divergente'], [2, 422, 'quantidade fora do limite']]) {
        const r = await http('PATCH', rota, json({ esperada, delta: -4 }));
        assert.equal(r.status, status);
        assert.deepEqual(r.dados, { erro });
        assert.deepEqual((await http('GET', rota)).dados, pedido);
    }
});

test('integracao: resultado no limite seguro, overflow e remoção liberam o ID', async (t) => {
    const http = await cliente(t);
    const max = Number.MAX_SAFE_INTEGER;
    await http('POST', '/pedidos', json({ ...pedido, quantidade: max - 1 }));
    assert.equal((await http('PATCH', rota, json({ esperada: max - 1, delta: 1 }))).status, 200);
    assert.equal((await http('PATCH', rota, json({ esperada: max, delta: 1 }))).status, 422);
    const removido = await http('PATCH', rota, json({ esperada: max, delta: -max }));
    assert.equal(removido.status, 200);
    assert.deepEqual(removido.dados, { ...pedido, quantidade: 0 });
    assert.equal((await http('GET', rota)).status, 404);
    assert.equal((await http('POST', '/pedidos', json(pedido))).status, 201);
});

test('integracao: PATCH concorrente com o mesmo valor esperado confirma uma única alteração', async (t) => {
    const http = await cliente(t);
    await http('POST', '/pedidos', json(pedido));
    const rs = await Promise.all([1, 4, -1].map(delta => http('PATCH', rota, json({ esperada: 2, delta }))));
    assert.deepEqual(rs.map(r => r.status).sort(), [200, 409, 409]);
    assert.deepEqual((await http('GET', rota)).dados, rs.find(r => r.status === 200)!.dados);
});


test('integracao: estoque pagina o estado após remoção e recadastro', async (contexto) => {
    const http = await cliente(contexto);
    for (const id of ['z', 'C', 'a']) {
        await http('POST', '/pedidos', json({id, sku:' A ', quantidade:2}));
    }
    await http('PATCH','/pedidos/C',json({esperada:2,delta:-2}));
    await http('POST','/pedidos',json({id:'C',sku:'B',quantidade:3}));
    const primeira = await http('GET','/estoque?sku=+A+&limite=1');
    assert.equal(primeira.status,200);
    assert.deepEqual(primeira.dados,{itens:[{id:'a',sku:' A ',quantidade:2}],total:2,proximo:'a'});
    const ultima = await http('GET','/estoque?sku=+A+&limite=1&depois=a');
    assert.deepEqual(ultima.dados,{itens:[{id:'z',sku:' A ',quantidade:2}],total:2,proximo:null});
});
test('integracao: estoque converte erros da consulta para HTTP', async (contexto) => {
    const http = await cliente(contexto);
    const invalida = await http('GET','/estoque?limite=1&limite=2');
    assert.equal(invalida.status,400);
    assert.deepEqual(invalida.dados,{erro:'consulta invalida'});
    const negada = await http('PATCH','/estoque');
    assert.equal(negada.status,405);
    assert.equal(negada.headers.allow,'GET');
});

import { interpretarPedido, interpretarAlteracao } from '../entrada.ts';
import { Registro } from '../registro.ts';
import { lerConsulta, paginar } from '../estoque.ts';

test('entrada: normaliza os campos extras e conserva texto', () => {
    assert.deepEqual(interpretarPedido({id:'a-2_',sku:'  café ',quantidade:3,x:1}),
        {id:'a-2_',sku:'  café ',quantidade:3});
});
test('entrada: rejeita quebra final e quantidade insegura', () => {
    assert.equal(interpretarPedido({id:'a\n',sku:'x',quantidade:1}),undefined);
    assert.equal(interpretarPedido({id:'a',sku:'x',quantidade:2**53}),undefined);
});
test('entrada: valida a mudança sem consultar o registro', () => {
    assert.deepEqual(interpretarAlteracao({esperada:1,delta:-4,id:'x'}),{esperada:1,delta:-4});
    assert.equal(interpretarAlteracao({esperada:0,delta:2}),undefined);
    assert.equal(interpretarAlteracao({esperada:1,delta:0}),undefined);
});
test('registro: criação duplicada conserva a primeira versão', () => {
    const registro = new Registro();
    assert.deepEqual(registro.criar(pedido),{sucesso:true,pedido});
    assert.deepEqual(registro.criar({...pedido,sku:'outro'}),{sucesso:false,motivo:'duplicado'});
    assert.deepEqual(registro.buscar(pedido.id),{sucesso:true,pedido});
});
test('registro: compara quantidade antes de aplicar a faixa', () => {
    const registro = new Registro();
    registro.criar(pedido);
    assert.deepEqual(registro.alterar(pedido.id,{esperada:3,delta:-9}),{sucesso:false,motivo:'divergente'});
    assert.deepEqual(registro.alterar(pedido.id,{esperada:2,delta:-9}),{sucesso:false,motivo:'limite'});
    assert.deepEqual(registro.ativos(),[pedido]);
});
test('registro: remoção retorna zero e deixa busca ausente', () => {
    const registro = new Registro();
    registro.criar(pedido);
    assert.deepEqual(registro.alterar(pedido.id,{esperada:2,delta:-2}),{sucesso:true,pedido:{...pedido,quantidade:0}});
    assert.deepEqual(registro.buscar(pedido.id),{sucesso:false,motivo:'ausente'});
    assert.deepEqual(registro.ativos(),[]);
});
test('estoque: consulta captura espaços e opcional ausente', () => {
    assert.deepEqual(lerConsulta(new URLSearchParams('sku=+É+&limite=03')),
        {sku:' É ',depois:null,limite:3});
    assert.deepEqual(lerConsulta(new URLSearchParams()),{sku:null,depois:null,limite:20});
});
test('estoque: consulta recusa duplicação, desconhecido e cursor inválido', () => {
    for (const query of ['sku=A&sku=B','x=1','depois=a%0A','limite=101','limite=1.0']) {
        assert.equal(lerConsulta(new URLSearchParams(query)),undefined);
    }
});
test('estoque: pagina pedidos prontos em ordem ASCII e sem mutação', () => {
    const ativos = ['z','b','_','A','x'].map(id=>Object.freeze({id,sku:id==='x'?'outro':'X',quantidade:1}));
    Object.freeze(ativos);
    const resultado = paginar(ativos,{sku:'X',depois:'A',limite:2});
    assert.deepEqual(resultado,{itens:[ativos[2],ativos[1]],total:4,proximo:'b'});
});
test('estoque: cursor fora da lista e vazio mantêm o total', () => {
    const resultado = paginar([pedido],{sku:null,depois:'z',limite:1});
    assert.deepEqual(resultado,{itens:[],total:1,proximo:null});
});
