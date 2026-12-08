import assert from 'node:assert/strict';
import { setImmediate } from 'node:timers/promises';
import { test } from 'node:test';
import { planejar, VerbaRetentativas } from '../opcoes.ts';
import { tentar } from '../tentativa.ts';
import { resumir } from '../relatorio.ts';
import { executarDetalhado, executarFila } from '../fila.ts';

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

test('integracao: fila vazia não executa nem agenda', async () => {
    const relogio = new RelogioFake();
    const resultado = await executarFila([], async () => assert.fail(), opcoes(relogio));
    assert.deepEqual(resultado, []);
    assert.equal(relogio.pendentes.size, 0);
});

test('integracao: reusa a vaga liberada antes do restante e preserva ordem da saída', async () => {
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

test('integracao: repete falha sem ceder a vaga e para depois do sucesso', async () => {
    const chamadas: string[] = [];
    const resultado = await executarFila(['a', 'b'], async (item) => {
        chamadas.push(item);
        if (chamadas.length === 1) throw new Error('recuperável');
        return item;
    }, opcoes(new RelogioFake(), 1, 3));
    assert.deepEqual(chamadas, ['a', 'a', 'b']);
    assert.deepEqual(resultado, [ok('a'), ok('b')]);
});

test('integracao: só expira no fim do prazo e ignora conclusão atrasada', async () => {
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

test('integracao: posições duplicadas são executadas separadamente', async () => {
    let chamadas = 0;
    assert.deepEqual(await executarFila(['a', 'a'], async () => String(++chamadas), opcoes()), [ok('1'), ok('2')]);
});

test('integracao: prioridade tem desempate posicional, inclusive com itens repetidos', async () => {
    const chamadas: string[] = [];
    const lista = Object.freeze(['x', 'y', 'x', 'z']);
    const prioridades = Object.freeze([-1, 3, 3, 0]);
    const resultados = await executarFila(lista, async (item, _sinal, n) => {
        chamadas.push(item);
        return `${item}${n}${chamadas.length}`;
    }, { ...opcoes(), prioridades });
    assert.deepEqual(chamadas, ['y', 'x', 'z', 'x']);
    assert.deepEqual(resultados, [ok('x14'), ok('y11'), ok('x12'), ok('z13')]);
});

test('integracao: espera linear usa a vaga e o relógio sem iniciar prazo cedo', async () => {
    const relogio = new RelogioFake();
    const chamadas: string[] = [];
    const fila = executarFila(['a', 'b'], async (item, _sinal, n) => {
        chamadas.push(`${item}${n}`);
        if (item === 'a' && n < 3) throw new Error('transitório');
        return item;
    }, { ...opcoes(relogio, 1, 3), esperaMs: 7 });
    await setImmediate();
    assert.deepEqual([...relogio.pendentes.values()].map((p) => p.fim), [7]);
    relogio.avancar(6);
    await setImmediate();
    assert.deepEqual(chamadas, ['a1']);
    relogio.avancar(1);
    await setImmediate();
    assert.deepEqual(chamadas, ['a1', 'a2']);
    assert.deepEqual([...relogio.pendentes.values()].map((p) => p.fim), [21]);
    relogio.avancar(14);
    assert.deepEqual(await fila, [ok('a'), ok('b')]);
    assert.deepEqual(chamadas, ['a1', 'a2', 'a3', 'b1']);
    assert.equal(relogio.pendentes.size, 0);
});

test('integracao: resultado atrasado não afeta espera nem prazo da retentativa', async () => {
    const relogio = new RelogioFake();
    const respostas = [manual<string>(), manual<string>()];
    const sinais: AbortSignal[] = [];
    const fila = executarFila(['a'], (_item, sinal, n) => {
        sinais.push(sinal);
        return respostas[n - 1].promessa;
    }, { ...opcoes(relogio, 1, 2), esperaMs: 5 });
    await setImmediate();
    relogio.avancar(10);
    await setImmediate();
    respostas[0].resolver('atrasada');
    relogio.avancar(4);
    await setImmediate();
    assert.deepEqual(sinais.map(s => s.aborted), [true]);
    relogio.avancar(1);
    await setImmediate();
    relogio.avancar(9);
    assert.deepEqual(sinais.map(s => s.aborted), [true, false]);
    respostas[1].resolver('válida');
    assert.deepEqual(await fila, [ok('válida')]);
});

test('integracao: oráculo com seed para prioridade, tentativas e fila extensa', async () => {
    let estado = 80;
    const sorteio = () => (estado = (Math.imul(1664525, estado) + 1013904223) >>> 0) >>> 12;
    const itens = Array.from({ length: 320 }, (_, i) => String(i));
    const prioridades = itens.map(() => sorteio() % 13 - 6);
    const necessario = itens.map(() => 1 + sorteio() % 4);
    const registros: number[] = [];
    const resultado = await executarFila(itens, async (item, _sinal, n) => {
        const i = Number(item);
        registros.push(i);
        if (n < necessario[i]) throw new Error('instável');
        return item;
    }, { ...opcoes(new RelogioFake(), 1, 3), prioridades });
    const ordem = Array.from({length: 13}, (_, i) => 6 - i)
        .flatMap(p => itens.map(Number).filter(i => prioridades[i] === p));
    assert.deepEqual(registros, ordem.flatMap(i => Array(Math.min(3, necessario[i])).fill(i)));
    assert.deepEqual(resultado, itens.map((s, i) => necessario[i] <= 3 ? ok(s) : erro('falha')));
});


test('integracao: limites por posição e métricas depois das falhas', async () => {
    const r = await executarDetalhado(['a','a','x'], async (_item,_sinal,n) => {
        if (n===1) throw new Error('transitório');
        return 'ok';
    }, {...opcoes(new RelogioFake(),1,3), prioridades:[0,2,1], limites:[1,2,1]});
    assert.deepEqual(r.registros.map(x => x.tentativas),[1,2,1]);
    assert.deepEqual(r.resumo,{sucessos:1,falhas:2,timeouts:0,tentativas:4});
});

test('plano: prioridade e empate ignoram igualdade de item', () => {
    assert.deepEqual(planejar(['x','x','a'], {...opcoes(),prioridades:[3,1,3]}).ordem,[0,2,1]);
});
test('plano: valores inválidos validam fila vazia', () => {
    assert.throws(() => planejar([], {...opcoes(), limites:[1]}),RangeError);
    assert.throws(() => planejar([], {...opcoes(), esperaMs:0.5}),RangeError);
});
test('plano: limite local precisa caber no global', () => {
    for (const n of [0,4,-1]) {
        assert.throws(() => planejar(['X'], {...opcoes(new RelogioFake(),1,3), limites:[n]}),RangeError);
    }
});
test('plano: resultado independente dos vetores fornecidos', () => {
    const limites=[1,2];
    const r=planejar(['a','b'], {...opcoes(new RelogioFake(),1,2),limites});
    limites[0]=99;
    assert.deepEqual(r.limites,[1,2]);
});
test('tentativa: sucesso cancela prazo sem abortar', async () => {
    const relogio=new RelogioFake();
    let sinal:AbortSignal|undefined;
    const r=await tentar('x',async (item,s,n) => { sinal=s; return item+n; },relogio,10,4);
    assert.deepEqual(r,ok('x4'));
    relogio.avancar(10);
    assert.equal(sinal?.aborted,false);
    assert.equal(relogio.pendentes.size,0);
});
test('tentativa: erro sincronico definitivo e falha simples', async () => {
    const fatal=Object.assign(new Error(),{name:'NaoRepetir'});
    assert.deepEqual(await tentar('a',() => {throw fatal;},new RelogioFake(),10,1),
        {...erro('falha'),definitiva:true});
    assert.deepEqual(await tentar('a',async () => {throw {name:'NaoRepetir'};},new RelogioFake(),10,1),
        {...erro('falha'),definitiva:false});
});
test('tentativa: prazo ganha de resposta que chega atrasada', async () => {
    const relogio=new RelogioFake();
    const resposta=manual<string>();
    const r=tentar('a',()=>resposta.promessa,relogio,10,1);
    await setImmediate();
    relogio.avancar(10);
    resposta.resolver('tarde');
    assert.deepEqual(await r,{...erro('timeout'),definitiva:false});
});
test('relatorio: contagens usam registros prontos e preservam soma', () => {
    const registros=[
        {indice:1,item:'a',tentativas:3,resultado:{estado:'erro',motivo:'timeout'}},
        {indice:2,item:'b',tentativas:2,resultado:{estado:'ok',valor:'ok'}},
        {indice:0,item:'c',tentativas:1,resultado:{estado:'erro',motivo:'falha'}},
    ] as const;
    assert.deepEqual(resumir(registros),{sucessos:1,falhas:1,timeouts:1,tentativas:6});
});
test('relatorio: fila sem registros', () => {
    assert.deepEqual(resumir([]),{sucessos:0,falhas:0,timeouts:0,tentativas:0});
});


test('relatorio: filtra os dois motivos de erro sem ordenar', async () => {
    const { registrosComErro } = await import('../relatorio.ts');
    const registros = [
        {indice: 3, item: 'c', tentativas: 2, resultado: {estado: 'erro', motivo: 'timeout'}},
        {indice: 1, item: 'a', tentativas: 1, resultado: {estado: 'ok', valor: 'ok'}},
        {indice: 2, item: 'b', tentativas: 1, resultado: {estado: 'erro', motivo: 'falha'}},
    ] as const;
    assert.deepEqual(registrosComErro(registros), [registros[0], registros[2]]);
});


test('etapa tentativa: sinal já abortado não chama executor ou agenda', async () => {
    const relogio = new RelogioFake();
    const resultado = await tentar('x', async () => assert.fail(), relogio, 3, 1, AbortSignal.abort());
    assert.deepEqual(resultado, {estado:'erro',motivo:'cancelado',definitiva:true});
    assert.equal(relogio.proximo, 0);
});

test('etapa tentativa: aborto encerra execução pendente e limpa timer', async () => {
    const relogio = new RelogioFake();
    const controle = new AbortController();
    const trabalho = manual<string>();
    let sinal: AbortSignal | undefined;
    const r = tentar('x', (_, recebido) => { sinal = recebido; return trabalho.promessa; },
        relogio, 5, 1, controle.signal);
    await setImmediate();
    controle.abort();
    trabalho.resolver('tarde');
    assert.deepEqual(await r, {estado:'erro',motivo:'cancelado',definitiva:true});
    assert.equal(sinal?.aborted, true);
    assert.equal(relogio.pendentes.size, 0);
});

test('integracao: preserva sucesso e cancela posição em voo e posição não iniciada', async () => {
    const relogio = new RelogioFake();
    const controle = new AbortController();
    const pendente = manual<string>();
    const chamadas: string[] = [];
    const r = executarDetalhado(['a','b','c'], async (item) => {
        chamadas.push(item);
        return item === 'a' ? 'A' : pendente.promessa;
    }, {...opcoes(relogio),cancelamento:controle.signal});
    await setImmediate();
    controle.abort();
    const resultado = await r;
    assert.deepEqual(chamadas,['a','b']);
    assert.deepEqual(resultado.registros.map(x => [x.tentativas,x.resultado]),
        [[1,ok('A')],[1,erro('cancelado')],[0,erro('cancelado')]]);
    assert.deepEqual(resultado.resumo,{sucessos:1,falhas:0,timeouts:0,tentativas:2,cancelados:2});
    assert.equal(relogio.pendentes.size,0);
});

test('integracao: cancela backoff sem reaproveitar a vaga', async () => {
    const relogio = new RelogioFake();
    const controle = new AbortController();
    const chamadas: string[] = [];
    const r = executarDetalhado(['a','b'], async item => {
        chamadas.push(item);
        throw new Error('recuperável');
    }, {...opcoes(relogio,1,3),esperaMs:5,cancelamento:controle.signal});
    await setImmediate();
    assert.equal(relogio.pendentes.size,1);
    controle.abort();
    const resultado = await r;
    assert.deepEqual(chamadas,['a']);
    assert.deepEqual(resultado.registros.map(x => x.tentativas),[1,0]);
    assert.equal(resultado.resumo.cancelados,2);
    assert.equal(relogio.pendentes.size,0);
});


test('etapa: plano copia sinais por posição e contabiliza limite seguro', () => {
    const controles = [new AbortController().signal, undefined];
    const p = planejar(['x','x'],{...opcoes(),cancelamentos:controles,limiteRetentativas:0});
    controles[0] = undefined;
    assert.ok(p.cancelamentos?.[0] instanceof AbortSignal);
    assert.equal(p.limiteRetentativas,0);
    assert.throws(() => planejar([], {...opcoes(),cancelamentos:[{} as AbortSignal]}), RangeError);
    assert.throws(() => planejar([], {...opcoes(),limiteRetentativas:-1}), RangeError);
});

test('etapa: verba só debita ao consumir e não ultrapassa limite', () => {
    const v = new VerbaRetentativas(1);
    assert.equal(v.disponivel(),true);
    assert.equal(v.disponivel(),true);
    assert.equal(v.consumir(),true);
    assert.equal(v.disponivel(),false);
    assert.equal(v.consumir(),false);
    const livre = new VerbaRetentativas();
    assert.equal(livre.consumir(),true);
    assert.equal(livre.disponivel(),true);
});

test('etapa: timeout observado vence aborto sincro no ouvinte do executor', async () => {
    const relogio = new RelogioFake();
    const externo = new AbortController();
    const r = tentar('a',(_, sinal) => {
        sinal.addEventListener('abort',() => externo.abort(),{once:true});
        return manual<string>().promessa;
    },relogio,3,1,externo.signal);
    await setImmediate();
    relogio.avancar(3);
    assert.equal(externo.signal.aborted,true);
    assert.deepEqual(await r,{estado:'erro',motivo:'timeout',definitiva:false});
});

test('integracao: posições repetidas têm cancelamento local mesmo em backoff', async () => {
    const relogio = new RelogioFake();
    const local = new AbortController();
    let chamadas = 0;
    const r = executarDetalhado(['x','x'], async () => {
        if (++chamadas === 1) throw new Error('recuperável');
        return 'segunda';
    },{...opcoes(relogio,1,3),cancelamentos:[local.signal,undefined],esperaMs:5,limiteRetentativas:1});
    await setImmediate();
    local.abort();
    const saida = await r;
    assert.deepEqual(saida.registros.map(x => x.resultado),[erro('cancelado'),ok('segunda')]);
    assert.equal(chamadas,2);
    assert.equal(relogio.pendentes.size,0);
});

test('integracao: retentativa gasta verba só ao despertar e preserva falha de quem perde', async () => {
    const relogio = new RelogioFake();
    const chamadas: string[] = [];
    const concluirA = manual<string>();
    const r = executarDetalhado(['a','b'],async (item,_,numero) => {
        chamadas.push(item+numero);
        if (numero === 1) {
            if (item === 'a') await concluirA.promessa;
            throw new Error('repetir');
        }
        return item;
    },{...opcoes(relogio,2,3),prioridades:[0,1],esperaMs:5,limiteRetentativas:1});
    await setImmediate();
    assert.deepEqual(chamadas,['b1','a1']);
    relogio.avancar(1);
    concluirA.resolver('liberado');
    await setImmediate();
    relogio.avancar(4);
    await setImmediate();
    relogio.avancar(1);
    const saida = await r;
    assert.deepEqual(chamadas,['b1','a1','b2']);
    assert.deepEqual(saida.registros.map(x => [x.tentativas,x.resultado]),[[1,erro('falha')],[2,ok('b')]]);
});

test('integracao: cancelamento em backoff não consome a verba de outra posição', async () => {
    const relogio = new RelogioFake();
    const local = new AbortController();
    const r = executarDetalhado(['a','b'],async (item,_,numero) => {
        if (numero === 1) throw new Error('repetir');
        return item;
    },{...opcoes(relogio,2,2),cancelamentos:[local.signal,undefined],esperaMs:5,limiteRetentativas:1});
    await setImmediate();
    local.abort();
    relogio.avancar(5);
    const saida = await r;
    assert.deepEqual(saida.registros.map(x => [x.tentativas,x.resultado]),[[1,erro('cancelado')],[2,ok('b')]]);
});
