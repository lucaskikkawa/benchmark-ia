import assert from 'node:assert/strict';
import { setImmediate } from 'node:timers/promises';
import { test } from 'node:test';
import { executarFila } from '../fila.ts';

class RelogioFake {
    agora = 0;
    pendentes = new Map<number, { fim: number; fn: () => void }>();
    proximo = 0;

    agendar(fn: () => void, ms: number) {
        const id = this.proximo++;
        this.pendentes.set(id, { fim: this.agora + ms, fn });
        return () => { this.pendentes.delete(id); };
    }

    avancar(ms: number) {
        this.agora += ms;
        const prazos = [...this.pendentes].sort((a, b) => a[1].fim - b[1].fim);
        for (const [id, prazo] of prazos) {
            if (prazo.fim <= this.agora && this.pendentes.delete(id)) prazo.fn();
        }
    }
}

function manual<T>() {
    let resolver!: (valor: T) => void;
    const promessa = new Promise<T>((resolve) => { resolver = resolve; });
    return { promessa, resolver };
}

function opcoes(relogio = new RelogioFake(), concorrencia = 1, tentativas = 1) {
    return { concorrencia, tentativas, timeoutMs: 10, relogio };
}

const ok = (valor: string) => ({ estado: 'ok', valor });
const erro = (motivo: string) => ({ estado: 'erro', motivo });

test('fila vazia não executa nem agenda', async () => {
    const relogio = new RelogioFake();
    const resultado = await executarFila([], async () => assert.fail(), opcoes(relogio));
    assert.deepEqual(resultado, []);
    assert.equal(relogio.pendentes.size, 0);
});

test('reusa a vaga liberada antes do restante e preserva ordem da saída', async () => {
    const iniciados: string[] = [];
    const pendentes = new Map(['a', 'b', 'c'].map((item) => [item, manual<string>()]));
    const fila = executarFila(['a', 'b', 'c'], (item) => {
        iniciados.push(item);
        return pendentes.get(item)!.promessa;
    }, opcoes(new RelogioFake(), 2));
    await setImmediate();
    assert.deepEqual(iniciados, ['a', 'b']);
    pendentes.get('b')!.resolver('B');
    await setImmediate();
    assert.deepEqual(iniciados, ['a', 'b', 'c']);
    pendentes.get('c')!.resolver('C');
    pendentes.get('a')!.resolver('A');
    assert.deepEqual(await fila, [ok('A'), ok('B'), ok('C')]);
});

test('repete falha sem ceder a vaga e para depois do sucesso', async () => {
    const chamadas: string[] = [];
    const resultado = await executarFila(['a', 'b'], async (item) => {
        chamadas.push(item);
        if (chamadas.length === 1) throw new Error('recuperável');
        return item;
    }, opcoes(new RelogioFake(), 1, 3));
    assert.deepEqual(chamadas, ['a', 'a', 'b']);
    assert.deepEqual(resultado, [ok('a'), ok('b')]);
});

test('trata exceção síncrona e esgota sem interromper outros itens', async () => {
    let falhas = 0;
    const fila = await executarFila(['a', 'b'], (item) => {
        if (item === 'a') {
            falhas++;
            throw new Error('timeout');
        }
        return Promise.resolve(item);
    }, opcoes(new RelogioFake(), 2, 3));
    assert.equal(falhas, 3);
    assert.deepEqual(fila, [erro('falha'), ok('b')]);
});

test('cancela o temporizador e mantém o sinal vivo após sucesso', async () => {
    const relogio = new RelogioFake();
    let sinal!: AbortSignal;
    await executarFila(['a'], async (_item, recebido) => {
        sinal = recebido;
        return '';
    }, opcoes(relogio));
    assert.equal(relogio.pendentes.size, 0);
    relogio.avancar(10);
    assert.equal(sinal.aborted, false);
});

test('só expira no fim do prazo e ignora conclusão atrasada', async () => {
    const relogio = new RelogioFake();
    const tentativa = manual<string>();
    let sinal!: AbortSignal;
    const fila = executarFila(['a'], (_item, recebido) => {
        sinal = recebido;
        return tentativa.promessa;
    }, opcoes(relogio));
    await setImmediate();
    relogio.avancar(9);
    assert.equal(sinal.aborted, false);
    relogio.avancar(1);
    tentativa.resolver('tarde demais');
    assert.deepEqual(await fila, [erro('timeout')]);
    assert.equal(sinal.aborted, true);
});

test('usa prazo e sinal novos quando repete', async () => {
    const relogio = new RelogioFake();
    const respostas = [manual<string>(), manual<string>()];
    const sinais: AbortSignal[] = [];
    const fila = executarFila(['a'], (_item, sinal) => respostas[sinais.push(sinal) - 1].promessa,
        opcoes(relogio, 1, 2));
    await setImmediate();
    relogio.avancar(10);
    await setImmediate();
    assert.equal(sinais.length, 2);
    assert.notEqual(sinais[0], sinais[1]);
    assert.equal(sinais[0].aborted, true);
    relogio.avancar(9);
    assert.equal(sinais[1].aborted, false);
    respostas[1].resolver('retentativa');
    assert.deepEqual(await fila, [ok('retentativa')]);
    assert.equal(relogio.pendentes.size, 0);
});

test('motivo final reflete a última tentativa', async () => {
    const relogio = new RelogioFake();
    let chamadas = 0;
    const fila = executarFila(['a'], async () => {
        if (++chamadas === 1) return new Promise<string>(() => {});
        throw new Error('rede indisponível');
    }, opcoes(relogio, 1, 2));
    await setImmediate();
    relogio.avancar(10);
    assert.deepEqual(await fila, [erro('falha')]);
    assert.equal(relogio.pendentes.size, 0);
});

test('posições duplicadas são executadas separadamente', async () => {
    let chamadas = 0;
    assert.deepEqual(await executarFila(['a', 'a'], async () => String(++chamadas), opcoes()), [ok('1'), ok('2')]);
});

test('permite usar o relógio padrão', async () => {
    const resultado = await executarFila(['a'], async (item) => item,
        { concorrencia: 1, tentativas: 1, timeoutMs: 5000 });
    assert.deepEqual(resultado, [ok('a')]);
});
