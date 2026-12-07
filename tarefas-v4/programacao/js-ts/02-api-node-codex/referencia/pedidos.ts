import { createServer } from 'node:http';
import type { IncomingMessage, ServerResponse } from 'node:http';
import { idValido, interpretarAlteracao, interpretarPedido, lerJson } from './entrada.ts';
import { lerConsulta, paginar } from './estoque.ts';
import { Registro } from './registro.ts';
import type { Conflito, Resultado } from './registro.ts';

interface Erro {
    status: number;
    mensagem: string;
}

const erros: Record<Conflito, Erro> = {
    ausente: { status: 404, mensagem: 'nao encontrado' },
    duplicado: { status: 409, mensagem: 'id duplicado' },
    divergente: { status: 409, mensagem: 'quantidade divergente' },
    limite: { status: 422, mensagem: 'quantidade fora do limite' },
};

function responder(resposta: ServerResponse, status: number, corpo: object, allow?: string): void {
    resposta.statusCode = status;
    resposta.setHeader('Content-Type', 'application/json; charset=utf-8');
    if (allow) resposta.setHeader('Allow', allow);
    resposta.end(JSON.stringify(corpo));
}

function responderErro(resposta: ServerResponse, erro: Erro): void {
    responder(resposta, erro.status, { erro: erro.mensagem });
}

function responderResultado(resposta: ServerResponse, resultado: Resultado, status = 200): void {
    if (resultado.sucesso) {
        responder(resposta, status, resultado.pedido);
    } else {
        responderErro(resposta, erros[resultado.motivo]);
    }
}

function negarMetodo(resposta: ServerResponse, allow: string): void {
    responder(resposta, 405, { erro: 'metodo nao permitido' }, allow);
}

async function criar(requisicao: IncomingMessage, resposta: ServerResponse, registro: Registro) {
    if (requisicao.method !== 'POST') return negarMetodo(resposta, 'POST');

    const pedido = interpretarPedido(await lerJson(requisicao));
    if (!pedido) return responder(resposta, 400, { erro: 'pedido invalido' });

    responderResultado(resposta, registro.criar(pedido), 201);
}

async function item(requisicao: IncomingMessage, resposta: ServerResponse, registro: Registro, id: string) {
    switch (requisicao.method) {
        case 'GET':
            return responderResultado(resposta, registro.buscar(id));
        case 'PATCH': {
            const alteracao = interpretarAlteracao(await lerJson(requisicao));
            if (!alteracao) return responder(resposta, 400, { erro: 'alteracao invalida' });
            return responderResultado(resposta, registro.alterar(id, alteracao));
        }
        default:
            return negarMetodo(resposta, 'GET, PATCH');
    }
}

export function criarServidor() {
    const registro = new Registro();

    return createServer(async (requisicao, resposta) => {
        const alvo = requisicao.url ?? '';
        const separador = alvo.indexOf('?');
        const caminho = separador < 0 ? alvo : alvo.slice(0, separador);

        if (caminho === '/estoque') {
            if (requisicao.method !== 'GET') return negarMetodo(resposta, 'GET');
            const query = separador < 0 ? '' : alvo.slice(separador + 1);
            const consulta = lerConsulta(new URLSearchParams(query));
            if (!consulta) return responder(resposta, 400, { erro: 'consulta invalida' });
            return responder(resposta, 200, paginar(registro.ativos(), consulta));
        }

        if (caminho === '/pedidos') return criar(requisicao, resposta, registro);
        if (caminho.startsWith('/pedidos/')) {
            const id = caminho.slice('/pedidos/'.length);
            if (idValido(id)) return item(requisicao, resposta, registro, id);
        }

        responderErro(resposta, erros.ausente);
    });
}
