/** Valide opções e separe prioridade de execução da ordem de resposta. */
export interface Relogio {
    agendar(fn: () => void, ms: number): () => void;
}

export interface Opcoes {
    concorrencia: number;
    tentativas: number;
    timeoutMs: number;
    esperaMs?: number;
    prioridades?: readonly number[];
    limites?: readonly number[];
    relogio?: Relogio;
    cancelamento?: AbortSignal;
    cancelamentos?: readonly (AbortSignal | undefined)[];
    limiteRetentativas?: number;
}

export interface Plano {
    ordem: number[];
    limites: number[];
    concorrencia: number;
    timeoutMs: number;
    esperaMs: number;
    cancelamentos?: (AbortSignal | undefined)[];
    limiteRetentativas?: number;
}

function validarNumero(valor: number, minimo: number, nome: string): void {
    if (!Number.isSafeInteger(valor) || valor < minimo) {
        throw new RangeError(`opção inválida: ${nome}`);
    }
}

function vetor(
    valor: readonly number[] | undefined,
    n: number,
    padrao: number,
    nome: string,
): number[] {
    if (valor === undefined) {
        return Array<number>(n).fill(padrao);
    }
    if (valor.length !== n || !valor.every(Number.isSafeInteger)) {
        throw new RangeError(`vetor inválido: ${nome}`);
    }
    return [...valor];
}

export function planejar(itens: readonly string[], opcoes: Opcoes): Plano {
    const { concorrencia, tentativas, timeoutMs, esperaMs = 0 } = opcoes;
    validarNumero(concorrencia, 1, 'concorrencia');
    validarNumero(tentativas, 1, 'tentativas');
    validarNumero(timeoutMs, 1, 'timeoutMs');
    validarNumero(esperaMs, 0, 'esperaMs');

    const prioridades = vetor(opcoes.prioridades, itens.length, 0, 'prioridades');
    const limites = vetor(opcoes.limites, itens.length, tentativas, 'limites');
    if (limites.some(limite => limite < 1 || limite > tentativas)) {
        throw new RangeError('limite fora da faixa');
    }

    const { cancelamentos, limiteRetentativas } = opcoes;
    if (cancelamentos !== undefined && (!Array.isArray(cancelamentos)
        || cancelamentos.length !== itens.length
        || cancelamentos.some(sinal => sinal !== undefined && !(sinal instanceof AbortSignal)))) {
        throw new RangeError('sinais inválidos');
    }
    if (limiteRetentativas !== undefined) {
        validarNumero(limiteRetentativas, 0, 'limiteRetentativas');
    }

    const ordem = itens.map((_, i) => i);
    ordem.sort((a, b) => prioridades[b] - prioridades[a] || a - b);
    return {
        ordem, limites, concorrencia, timeoutMs, esperaMs,
        ...(cancelamentos === undefined ? {} : { cancelamentos: [...cancelamentos] }),
        ...(limiteRetentativas === undefined ? {} : { limiteRetentativas }),
    };
}


export class VerbaRetentativas {
    private saldo: number | undefined;

    constructor(limite?: number) {
        if (limite !== undefined) validarNumero(limite, 0, 'limiteRetentativas');
        this.saldo = limite;
    }

    disponivel(): boolean {
        return this.saldo === undefined || this.saldo > 0;
    }

    consumir(): boolean {
        if (!this.disponivel()) return false;
        if (this.saldo !== undefined) this.saldo--;
        return true;
    }
}
