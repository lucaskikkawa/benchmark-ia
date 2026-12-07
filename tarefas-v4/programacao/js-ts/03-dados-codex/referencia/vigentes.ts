import type { Versao } from './entrada.ts';

function substitui(atual: Versao, anterior: Versao): boolean {
    if (atual.versao !== anterior.versao) {
        return atual.versao > anterior.versao;
    }

    const manualAtual = atual.manual === true;
    const manualAnterior = anterior.manual === true;
    if (manualAtual !== manualAnterior) {
        return manualAtual;
    }

    // O laço já percorre as ocorrências em ordem de entrada.
    return true;
}

export function selecionarVigentes(
    versoes: readonly Versao[],
    ateVersao?: number,
): Versao[] {
    const escolhidos = new Map<string, Versao>();
    for (const registro of versoes) {
        if (ateVersao !== undefined && registro.versao > ateVersao) {
            continue;
        }

        const anterior = escolhidos.get(registro.id);
        if (anterior === undefined || substitui(registro, anterior)) {
            escolhidos.set(registro.id, registro);
        }
    }

    return [...escolhidos.values()].map(registro => ({ ...registro }));
}
