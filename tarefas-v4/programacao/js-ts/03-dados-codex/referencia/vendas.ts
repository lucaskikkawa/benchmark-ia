/** Pontos de entrada e conciliação dos totais do extrato. */

import { lerVersoes } from './entrada.ts';
import type { Versao } from './entrada.ts';
import { selecionarVigentes } from './vigentes.ts';
import { agregar, compararGrupos, filtrarMinimo, paginar } from './agregacao.ts';
import type { Mudanca, Pagina, Resumo } from './agregacao.ts';

export type Opcoes = {
    ateVersao?: number;
    minPedidos?: number;
    limite?: number;
    depois?: string;
};

export type Fechamento = Pagina & {
    totalPedidos: number;
    totalCentavos: number;
};

function validar(opcoes: Opcoes): void {
    const numericas = ['ateVersao', 'minPedidos', 'limite'] as const;
    for (const nome of numericas) {
        const valor = opcoes[nome];
        if (valor !== undefined && (!Number.isSafeInteger(valor) || valor < 0)) {
            throw new RangeError(`opção inválida: ${nome}`);
        }
    }

    if (opcoes.depois !== undefined
        && (typeof opcoes.depois !== 'string' || opcoes.depois.length === 0)) {
        throw new RangeError('cursor inválido');
    }
}

function preparar(versoes: readonly Versao[], opcoes: Opcoes): Resumo[] {
    const vigentes = selecionarVigentes(versoes, opcoes.ateVersao);
    return agregar(vigentes);
}

function conciliarTotais(canais: readonly Resumo[]): Pick<Fechamento, 'totalPedidos' | 'totalCentavos'> {
    let totalPedidos = 0;
    let totalCentavos = 0;
    for (const canal of canais) {
        totalPedidos += canal.pedidos;
        totalCentavos += canal.centavos;
    }

    return { totalPedidos, totalCentavos };
}

export function resumirVendas(versoes: readonly Versao[], opcoes: Opcoes = {}): Resumo[] {
    validar(opcoes);
    const grupos = preparar(versoes, opcoes);
    const pagina = paginar(grupos, opcoes.minPedidos, opcoes.limite, opcoes.depois);
    return pagina.canais;
}

export function fecharVendas(texto: string, opcoes: Opcoes = {}): Fechamento {
    validar(opcoes);
    const versoes = lerVersoes(texto);
    const grupos = preparar(versoes, opcoes);
    const pagina = paginar(grupos, opcoes.minPedidos, opcoes.limite, opcoes.depois);
    const visiveis = filtrarMinimo(grupos, opcoes.minPedidos ?? 1);

    return {
        ...pagina,
        ...conciliarTotais(visiveis),
    };
}


function campoCsv(valor: string): string {
    return /[",\r\n]/.test(valor) ? '"' + valor.replaceAll('"', '""') + '"' : valor;
}

export function exportarCsv(canais: readonly Resumo[]): string {
    const linhas = ['canal,pedidos,centavos'];
    for (const canal of canais) {
        const colunas = [
            campoCsv(canal.canal),
            String(canal.pedidos),
            String(canal.centavos),
        ];
        linhas.push(colunas.join(','));
    }
    return linhas.join('\r\n') + '\r\n';
}


export function conciliarVendas(
    texto: string,
    deVersao: number,
    ateVersao: number,
    minPedidos = 1,
): Mudanca[] {
    if ([deVersao, ateVersao, minPedidos].some(numero => !Number.isSafeInteger(numero) || numero < 0)
        || deVersao > ateVersao) {
        throw new RangeError('cortes ou mínimo inválidos');
    }

    const versoes = lerVersoes(texto);
    const antes = preparar(versoes, { ateVersao: deVersao });
    const depois = preparar(versoes, { ateVersao });
    return compararGrupos(antes, depois, minPedidos);
}
