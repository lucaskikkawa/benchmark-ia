"""Emissão de respostas WSGI e validação de retratos HTTP por ETag."""

from dataclasses import dataclass, field
from hashlib import sha256
from http import HTTPStatus
import json


def calcular_etag(dados: bytes) -> str:
    """Use um identificador forte calculado sobre os bytes efetivamente servidos."""
    digest = sha256(dados).hexdigest()
    return f'"{digest}"'


@dataclass
class Resposta:
    status: HTTPStatus
    corpo: object
    cabecalhos: list[tuple[str, str]] = field(default_factory=list)

    def emitir(self, start_response, if_none_match=None):
        cabecalhos = [('Content-Type', 'application/json'), *self.cabecalhos]
        status = self.status
        dados = json.dumps(self.corpo, ensure_ascii=False).encode('utf-8')

        if status == HTTPStatus.OK:
            etag = calcular_etag(dados)
            cabecalhos.append(('ETag', etag))
            if if_none_match == etag:
                status = HTTPStatus.NOT_MODIFIED
                dados = b''
                cabecalhos.pop(0)

        start_response(f'{status.value} {status.phrase}', cabecalhos)
        return [dados] if dados else []
