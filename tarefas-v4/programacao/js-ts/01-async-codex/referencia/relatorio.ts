import type { Resultado } from './tentativa.ts';

export interface Registro {
    indice: number;
    item: string;
    tentativas: number;
    resultado: Resultado;
}

export interface Resumo {
    sucessos: number;
    falhas: number;
    timeouts: number;
    tentativas: number;
    cancelados?: number;
}

export function resumir(registros: readonly Registro[]): Resumo {
    const resumo: Resumo = {
        sucessos: 0,
        falhas: 0,
        timeouts: 0,
        tentativas: 0,
    };

    for (const registro of registros) {
        resumo.tentativas += registro.tentativas;
        const resultado = registro.resultado;
        if (resultado.estado === 'ok') {
            resumo.sucessos++;
        } else if (resultado.motivo === 'cancelado') {
            resumo.cancelados = (resumo.cancelados ?? 0) + 1;
        } else if (resultado.motivo === 'timeout') {
            resumo.timeouts++;
        } else {
            resumo.falhas++;
        }
    }

    return resumo;
}


export function registrosComErro(registros: readonly Registro[]): Registro[] {
    const falhas = registros.filter(({ resultado }) => resultado.estado === 'erro');
    return falhas;
}
