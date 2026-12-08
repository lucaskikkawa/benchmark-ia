/** Leitura do contrato externo, antes de aplicar as regras de vigência. */
export type Versao = {
    id: string;
    canal: string;
    versao: number;
    estado: 'pago' | 'pendente' | 'cancelado';
    centavos: number;
    manual?: boolean;
    estorno?: number;
};

function inteiroNaoNegativo(valor: unknown): valor is number {
    return typeof valor === 'number' && Number.isSafeInteger(valor) && valor >= 0;
}

function textoNaoVazio(valor: unknown): valor is string {
    return typeof valor === 'string' && valor.length > 0;
}

function estadoValido(valor: unknown): valor is Versao['estado'] {
    return valor === 'pago' || valor === 'pendente' || valor === 'cancelado';
}

function registro(valor: unknown): Versao {
    if (!valor || typeof valor !== 'object' || Array.isArray(valor)) {
        throw new TypeError('registro inválido');
    }

    const campos = valor as Record<string, unknown>;
    const { id, canal, versao, estado, centavos, estorno, manual } = campos;
    if (!textoNaoVazio(id) || !textoNaoVazio(canal)) {
        throw new TypeError('ID ou canal inválido');
    }
    if (!inteiroNaoNegativo(versao) || !inteiroNaoNegativo(centavos)) {
        throw new TypeError('versão ou valor inválido');
    }
    if (!estadoValido(estado)) {
        throw new TypeError('estado inválido');
    }
    if (estorno !== undefined && (!inteiroNaoNegativo(estorno) || estorno > centavos)) {
        throw new TypeError('estorno inválido');
    }
    if (manual !== undefined && typeof manual !== 'boolean') {
        throw new TypeError('indicador inválido');
    }

    const versaoValida: Versao = { id, canal, versao, estado, centavos };
    if (manual !== undefined) versaoValida.manual = manual;
    if (estorno !== undefined) versaoValida.estorno = estorno;
    return versaoValida;
}

export function lerVersoes(texto: string): Versao[] {
    let dados: unknown;
    try {
        dados = JSON.parse(texto);
    } catch {
        throw new TypeError('JSON inválido');
    }

    if (!Array.isArray(dados)) {
        throw new TypeError('esperada uma lista de versões');
    }

    return dados.map(registro);
}
