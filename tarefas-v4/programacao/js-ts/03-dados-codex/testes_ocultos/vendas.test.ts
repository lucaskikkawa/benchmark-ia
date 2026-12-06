import assert from 'node:assert/strict';
import { test } from 'node:test';
import { resumirVendas } from '../vendas.ts';

function registro(id: string, versao: number, canal: string, centavos: number,
                  estado: 'pago' | 'pendente' | 'cancelado' = 'pago') {
    return { id, versao, canal, estado, centavos };
}

const resumo = (canal: string, pedidos: number, centavos: number) => ({ canal, pedidos, centavos });

test('soma pedidos pagos do mesmo canal', () => {
    assert.deepEqual(resumirVendas([registro('1', 1, 'web', 80), registro('2', 1, 'web', 7)]), [
        resumo('web', 2, 87),
    ]);
});

test('escolhe maior versão mesmo fora de ordem', () => {
    assert.deepEqual(resumirVendas([registro('1', 9, 'web', 20), registro('1', 2, 'web', 90)]), [
        resumo('web', 1, 20),
    ]);
});

test('última ocorrência vence no empate de versão', () => {
    assert.deepEqual(resumirVendas([
        registro('1', 2, 'loja', 71), registro('2', 3, 'app', 8), registro('1', 2, 'web', 12),
    ]), [resumo('web', 1, 12), resumo('app', 1, 8)]);
});

test('cancelamento e pendência excluem versões antigas pagas', () => {
    assert.deepEqual(resumirVendas([
        registro('1', 0, 'web', 50), registro('2', 1, 'loja', 90),
        registro('2', 2, 'loja', 90, 'pendente'), registro('1', 2, 'web', 50, 'cancelado'),
    ]), []);
});

test('versão mais nova movimenta pedido de canal', () => {
    assert.deepEqual(resumirVendas([
        registro('1', 0, 'site', 99), registro('1', 1, 'app', 17), registro('2', 1, 'site', 11),
    ]), [resumo('app', 1, 17), resumo('site', 1, 11)]);
});

test('pedido pago com preço zero conta', () => {
    assert.deepEqual(resumirVendas([registro('1', 0, 'app', 0)]), [resumo('app', 1, 0)]);
});

test('ordenamento de empate usa unidades de código', () => {
    assert.deepEqual(resumirVendas([
        registro('1', 1, 'a', 7), registro('2', 1, 'Á', 7), registro('3', 1, 'Z', 7), registro('4', 1, 'b', 8),
    ]), [resumo('b', 1, 8), resumo('Z', 1, 7), resumo('a', 1, 7), resumo('Á', 1, 7)]);
});

test('ids e canais de nome especial são chaves comuns', () => {
    assert.deepEqual(resumirVendas([
        registro('__proto__', 0, 'constructor', 1), registro('constructor', 0, '__proto__', 4),
    ]), [resumo('__proto__', 1, 4), resumo('constructor', 1, 1)]);
});

test('entrada vazia', () => {
    assert.deepEqual(resumirVendas([]), []);
});

test('entrada congelada fica intacta', () => {
    const entrada = Object.freeze([Object.freeze(registro('Z', 3, 'web', 4)), Object.freeze(registro('A', 0, 'web', 1))]);
    assert.deepEqual(resumirVendas(entrada), [resumo('web', 2, 5)]);
    assert.deepEqual(entrada.map((r) => r.id), ['Z', 'A']);
});
