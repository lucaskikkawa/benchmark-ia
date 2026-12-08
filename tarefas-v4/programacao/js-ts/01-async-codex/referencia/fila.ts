import { planejar, VerbaRetentativas } from './opcoes.ts';
import type { Opcoes, Plano, Relogio } from './opcoes.ts';
import { pausar, relogioPadrao, tentar } from './tentativa.ts';
import type { Executar, Resultado } from './tentativa.ts';
import { resumir } from './relatorio.ts';
import type { Registro, Resumo } from './relatorio.ts';

export interface Execucao {
    registros: Registro[];
    resumo: Resumo;
}

async function executarPosicao(
    indice: number,
    item: string,
    executar: Executar,
    relogio: Relogio,
    plano: Plano,
    verba: VerbaRetentativas,
    cancelamento?: AbortSignal,
): Promise<Registro> {
    const limite = plano.limites[indice];
    let ultimaFalha: Registro | undefined;
    for (let numero = 1; numero <= limite; numero++) {
        if (cancelamento?.aborted) {
            return { indice, item, tentativas: numero - 1, resultado: { estado: 'erro', motivo: 'cancelado' } };
        }

        if (numero > 1 && !verba.consumir()) return ultimaFalha!;
        const tentativa = await tentar(item, executar, relogio, plano.timeoutMs, numero, cancelamento);
        if (tentativa.estado === 'ok') {
            return {
                indice,
                item,
                tentativas: numero,
                resultado: tentativa,
            };
        }

        ultimaFalha = {
            indice, item, tentativas: numero,
            resultado: { estado: 'erro', motivo: tentativa.motivo },
        };
        if (tentativa.definitiva || numero === limite || (!cancelamento?.aborted && !verba.disponivel())) {
            return ultimaFalha;
        }

        await pausar(relogio, numero * plano.esperaMs, cancelamento);
    }

    // A validação garante ao menos uma tentativa para toda posição.
    throw new Error('posição sem tentativa');
}

export async function executarDetalhado(
    itens: readonly string[],
    executar: Executar,
    opcoes: Opcoes,
): Promise<Execucao> {
    const plano = planejar(itens, opcoes);
    const relogio = opcoes.relogio ?? relogioPadrao;
    const registros = new Array<Registro>(itens.length);
    const verba = new VerbaRetentativas(plano.limiteRetentativas);
    let proximo = 0;

    async function trabalhador(): Promise<void> {
        while (proximo < plano.ordem.length) {
            const indice = plano.ordem[proximo++];
            const item = itens[indice];
            const local = plano.cancelamentos?.[indice];
            const global = opcoes.cancelamento;
            const sinal = local && global ? AbortSignal.any([local, global]) : local ?? global;
            registros[indice] = await executarPosicao(indice, item, executar, relogio, plano, verba, sinal);
        }
    }

    const quantidade = Math.min(itens.length, plano.concorrencia);
    await Promise.all(Array.from({ length: quantidade }, trabalhador));

    return {
        registros,
        resumo: resumir(registros),
    };
}

export async function executarFila(
    itens: readonly string[],
    executar: Executar,
    opcoes: Opcoes,
): Promise<Resultado[]> {
    const execucao = await executarDetalhado(itens, executar, opcoes);
    return execucao.registros.map(registro => registro.resultado);
}
