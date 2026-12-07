import assert from 'node:assert/strict';
import { test } from 'node:test';
import { lerVersoes } from '../entrada.ts';
import { selecionarVigentes } from '../vigentes.ts';
import { agregar, compararGrupos, paginar } from '../agregacao.ts';
import { conciliarVendas, exportarCsv, fecharVendas, resumirVendas } from '../vendas.ts';

function registro(id: string, versao: number, canal: string, centavos: number,
                  estado: 'pago' | 'pendente' | 'cancelado' = 'pago') {
    return { id, versao, canal, estado, centavos };
}

const resumo = (canal: string, pedidos: number, centavos: number) => ({ canal, pedidos, centavos });

test('integracao: escolhe maior versão mesmo fora de ordem', () => {
    assert.deepEqual(resumirVendas([registro('1', 9, 'web', 20), registro('1', 2, 'web', 90)]), [
        resumo('web', 1, 20),
    ]);
});

test('integracao: última ocorrência vence no empate de versão', () => {
    assert.deepEqual(resumirVendas([
        registro('1', 2, 'loja', 71), registro('2', 3, 'app', 8), registro('1', 2, 'web', 12),
    ]), [resumo('web', 1, 12), resumo('app', 1, 8)]);
});

test('integracao: cancelamento e pendência excluem versões antigas pagas', () => {
    assert.deepEqual(resumirVendas([
        registro('1', 0, 'web', 50), registro('2', 1, 'loja', 90),
        registro('2', 2, 'loja', 90, 'pendente'), registro('1', 2, 'web', 50, 'cancelado'),
    ]), []);
});

test('integracao: ids e canais de nome especial são chaves comuns', () => {
    assert.deepEqual(resumirVendas([
        registro('__proto__', 0, 'constructor', 1), registro('constructor', 0, '__proto__', 4),
    ]), [resumo('__proto__', 1, 4), resumo('constructor', 1, 1)]);
});

test('integracao: corte inclusivo acontece antes da seleção da versão vigente', () => {
    const dados = [registro('a', 3, 'loja', 11, 'cancelado'), registro('a', 0, 'loja', 4),
                   registro('a', 2, 'web', 8), registro('b', 3, 'web', 9)];
    assert.deepEqual(resumirVendas(dados, { ateVersao: 2 }), [resumo('web', 1, 8)]);
    assert.deepEqual(resumirVendas(dados, { ateVersao: 0 }), [resumo('loja', 1, 4)]);
});

test('integracao: manual só ganha dentro da mesma versão antes de filtrar pagos', () => {
    assert.deepEqual(resumirVendas([
        { ...registro('a', 1, 'web', 3, 'cancelado'), manual: true }, registro('a', 1, 'web', 9),
        { ...registro('b', 3, 'web', 10), manual: true }, registro('b', 4, 'loja', 4, 'pendente'),
        { ...registro('c', 2, 'web', 5), manual: true }, { ...registro('c', 2, 'web', 6), manual: true },
    ]), [resumo('web', 1, 6)]);
});

test('integracao: normaliza só canal e usa estorno da versão vigente', () => {
    assert.deepEqual(resumirVendas([
        { ...registro('é', 0, 'Café', 20), estorno: 19 },
        { ...registro('é', 1, 'Cafe\u0301', 25), estorno: 25 },
        { ...registro('e\u0301', 1, 'Café', 21), estorno: 4 },
        registro('z', 0, 'café', 9),
    ]), [resumo('Café', 2, 17), resumo('café', 1, 9)]);
});

test('integracao: contagem desempata receita e é filtrada antes do limite', () => {
    const entrada = [registro('1', 0, 'z', 4), registro('2', 0, 'z', 6),
                     registro('3', 0, 'a', 10), registro('4', 0, 'x', 100)];
    assert.deepEqual(resumirVendas(entrada), [resumo('x', 1, 100), resumo('z', 2, 10), resumo('a', 1, 10)]);
    assert.deepEqual(resumirVendas(entrada, { minPedidos: 2, limite: 1 }), [resumo('z', 2, 10)]);
    assert.deepEqual(resumirVendas(entrada, { limite: 0 }), []);
});

test('integracao: oráculo independente em lote de versões gerado com seed', () => {
    let seed = 9339;
    const sortear = () => (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) >>> 11;
    const estados = ['pago', 'pendente', 'cancelado'] as const;
    const canais = ['Café', 'Cafe\u0301', 'Á', 'Z', '__proto__'];
    const versoes = Array.from({ length: 1800 }, () => {
        const c = sortear() % 101;
        return { ...registro(String(sortear() % 490), sortear() % 5, canais[sortear()%5], c, estados[sortear()%3]),
                 manual: sortear()%3 === 0, estorno: sortear() % (c + 1) };
    });
    const escolhidos = [...new Set(versoes.map(r => r.id))].flatMap(id =>
        versoes.filter(r => r.id === id && r.versao <= 3).reverse()
            .sort((a,b) => b.versao - a.versao || Number(b.manual) - Number(a.manual)).slice(0, 1)
            .filter(r => r.estado === 'pago'));
    const esperados = [...new Set(canais.map(c => c.normalize()))].map(c => {
        const grupo = escolhidos.filter(r => r.canal.normalize() === c);
        return resumo(c, grupo.length, grupo.reduce((s,r) => s + r.centavos - r.estorno, 0));
    }).filter(r => r.pedidos >= 3).sort((a,b) => b.centavos - a.centavos || b.pedidos - a.pedidos
        || (a.canal < b.canal ? -1 : 1)).slice(0, 4);
    assert.deepEqual(resumirVendas(versoes, { ateVersao: 3, minPedidos: 3, limite: 4 }), esperados);
});


test('integracao: página JSON concilia totais antes do cursor', () => {
    const dados = [registro('a',0,'Web',55), registro('b',0,'Á',5),
                   registro('a',2,'Web',99,'cancelado'), registro('z',1,'U',6)];
    assert.deepEqual(fecharVendas(JSON.stringify(dados), {ateVersao:1,depois:'Web',limite:1}), {
        canais:[resumo('U',1,6)], totalCanais:3, proximo:'U', totalPedidos:3, totalCentavos:66,
    });
});

test('entrada: não normaliza IDs e ignora rótulos desconhecidos', () => {
    const r = registro(' E\u0301 ',1,'Cafe\u0301',10);
    assert.deepEqual(lerVersoes(JSON.stringify([{...r, observacao: 99}])),[r]);
});
test('entrada: converte JSON inválido em TypeError', () => {
    for (const texto of ['{','{}','[null]']) assert.throws(() => lerVersoes(texto),TypeError);
});
test('entrada: valida a relação estorno e valor seguro', () => {
    for (const ext of [{estorno:11},{centavos:2**53},{manual:1},{versao:-1}]) {
        assert.throws(() => lerVersoes(JSON.stringify([{...registro('Z',0,'a',10),...ext}])),TypeError);
    }
});
test('vigentes: desempata manual antes de última ocorrência', () => {
    const r = {...registro('a',1,'X',0,'cancelado'), manual:true};
    assert.deepEqual(selecionarVigentes([r,registro('a',1,'Y',8)]),[r]);
});
test('vigentes: ordem de primeira aparição no recorte', () => {
    const dados = [registro('a',7,'X',5),registro('b',0,'X',4),registro('a',1,'X',1)];
    assert.deepEqual(selecionarVigentes(dados,1),[dados[1],dados[2]]);
});
test('vigentes: não compartilha registros retornados', () => {
    const r = registro('a',0,'X',10);
    selecionarVigentes([r])[0].centavos=42;
    assert.equal(r.centavos,10);
});
test('agregacao: agrupa NFC preservando caixa e conta estorno completo', () => {
    assert.deepEqual(agregar([registro('a',1,'Cafe\u0301',3),
        {...registro('b',1,'Café',30),estorno:30},registro('c',1,'café',1)]),
        [resumo('Café',2,3),resumo('café',1,1)]);
});
test('agregacao: soma tem precedencia sobre quantidade', () => {
    assert.deepEqual(agregar([registro('x',1,'A',9),registro('y',1,'B',5),registro('z',1,'B',3)]),
                     [resumo('A',1,9),resumo('B',2,8)]);
});
test('pagina: cursor deve estar entre os filtrados', () => {
    assert.throws(() => paginar([resumo('X',1,100),resumo('Y',2,80)],2,0,'X'),RangeError);
});
test('pagina: soma de canais ignora recorte de limite', () => {
    assert.deepEqual(paginar([resumo('Z',2,100),resumo('A',2,1),resumo('X',2,0)],2,1,'Z'),
        {canais:[resumo('A',2,1)],totalCanais:3,proximo:'A'});
});


test('etapa: CSV preserva ordem, cabeçalho, fim e escapes', () => {
    const canais = Object.freeze([
        Object.freeze(resumo('z,"B"\r\nC', 2, 0)),
        Object.freeze(resumo(' á ', 1, 15)),
        Object.freeze(resumo('a', 0, 0)),
    ]);
    assert.equal(exportarCsv(canais), 'canal,pedidos,centavos\r\n"z,""B""\r\nC",2,0\r\n á ,1,15\r\na,0,0\r\n');
    assert.equal(exportarCsv([]), 'canal,pedidos,centavos\r\n');
});

test('etapa: concilia entrada, saída e mudanças observáveis sobre retratos prontos', () => {
    const antes = Object.freeze([resumo('B', 2, 50), resumo('C', 2, 10), resumo('x', 4, 100), resumo('fora', 1, 120)]);
    const depois = Object.freeze([resumo('A', 2, 50), resumo('C', 1, 70), resumo('x', 4, 100)]);
    assert.deepEqual(compararGrupos(antes, depois, 2), [
        {canal:'C',deltaPedidos:-1,deltaCentavos:60},
        {canal:'A',deltaPedidos:2,deltaCentavos:50},
        {canal:'B',deltaPedidos:-2,deltaCentavos:-50},
    ]);
});

test('etapa: desempata por volume absoluto quando receita empata', () => {
    assert.deepEqual(compararGrupos([resumo('a', 1, 0),resumo('b', 3, 0)], [resumo('c', 4, 0)]), [
        {canal:'c',deltaPedidos:4,deltaCentavos:0},
        {canal:'b',deltaPedidos:-3,deltaCentavos:0},
        {canal:'a',deltaPedidos:-1,deltaCentavos:0},
    ]);
});

test('integracao: exporta só a página fechada e mantém valores líquidos', () => {
    const entrada = JSON.stringify([
        registro('a',1,'L, "Z"',90),
        {...registro('b',2,'L, "Z"',110),estorno:100},
        registro('c',1,'fora',8),
    ]);
    const pagina = fecharVendas(entrada, {limite:1});
    assert.equal(pagina.totalCentavos,108);
    assert.equal(exportarCsv(pagina.canais),'canal,pedidos,centavos\r\n"L, ""Z""",2,100\r\n');
});

test('integracao: cortes, precedência manual e NFC reconciliam mudança e cancelamento', () => {
    const texto = JSON.stringify([
        registro('x',3,'fora',999), registro('x',1,'Cafe\u0301',50), registro('y',2,'Café',70),
        registro('y',3,'Café',70,'cancelado'), registro('x',2,'fora',90),
        {...registro('x',2,'Café',80),manual:true,estorno:50},
        registro('x',2,'fora',999), registro('x',4,'fora',999),
    ]);
    assert.deepEqual(conciliarVendas(texto,1,2),[{canal:'Café',deltaPedidos:1,deltaCentavos:50}]);
    assert.deepEqual(conciliarVendas(texto,2,3),[
        {canal:'fora',deltaPedidos:1,deltaCentavos:999},
        {canal:'Café',deltaPedidos:-2,deltaCentavos:-100},
    ]);
    assert.deepEqual(conciliarVendas(texto,2,2),[]);
});

test('integracao: ordem de validação independe do conteúdo e exige cortes presentes', () => {
    for (const [de, ate, minimo] of [[3,2,1],[-1,0,1],[0,1,-1],[1,2,1.5],[0,2**53,1],[undefined,1,1]]) {
        assert.throws(() => conciliarVendas('{',de!,ate!,minimo), RangeError);
    }
    assert.throws(() => conciliarVendas('{',1,2), TypeError);
});
