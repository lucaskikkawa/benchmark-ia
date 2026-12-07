"""Regras da agenda de salas (sem nenhum parsing de texto)."""

from modelo import ABERTURA, FECHAMENTO, Conflito, Evento, EventoInexistente, HorarioInvalido, IdDuplicado


class Agenda:
    def __init__(self) -> None:
        # chave = id.casefold(); a ordem de inserção define o "primeiro" conflito
        self._eventos: dict[str, Evento] = {}

    def existe(self, id: str) -> bool:
        return id.casefold() in self._eventos

    def adicionar(self, evento: Evento) -> None:
        if self.existe(evento.id):
            raise IdDuplicado(evento.id)
        if evento.fim <= evento.inicio:
            raise HorarioInvalido(evento.id)
        for existente in self._eventos.values():
            if evento.sobrepoe(existente):
                raise Conflito(existente)
        self._eventos[evento.id.casefold()] = evento

    def mover(self, id: str, data: str, inicio: int, fim: int, sala: str) -> None:
        """Muda data/horário/sala mantendo id original, título e a posição na ordem de inserção."""
        chave = id.casefold()
        if chave not in self._eventos:
            raise EventoInexistente(id)
        if fim <= inicio:
            raise HorarioInvalido(id)
        atual = self._eventos[chave]
        novo = Evento(atual.id, atual.titulo, data, inicio, fim, sala)
        for existente in self._eventos.values():
            if existente is not atual and novo.sobrepoe(existente):
                raise Conflito(existente)
        self._eventos[chave] = novo  # chave existente: a posição no dict não muda

    def _ocupados(self, data: str, sala: str) -> list[tuple[int, int]]:
        """Intervalos dos eventos da data/sala cortados em [ABERTURA, FECHAMENTO), em ordem."""
        return sorted(
            (max(e.inicio, ABERTURA), min(e.fim, FECHAMENTO))
            for e in self._eventos.values()
            if e.data == data and e.sala.casefold() == sala.casefold()
            and max(e.inicio, ABERTURA) < min(e.fim, FECHAMENTO)
        )

    def ocupacao(self, data: str, sala: str) -> int:
        """Minutos ocupados da sala na data dentro de [ABERTURA, FECHAMENTO)."""
        return sum(fim - inicio for inicio, fim in self._ocupados(data, sala))

    def livres(self, data: str, sala: str) -> list[tuple[int, int]]:
        """Janelas livres (inicio, fim) da sala na data, dentro de [ABERTURA, FECHAMENTO)."""
        janelas, cursor = [], ABERTURA
        for inicio, fim in self._ocupados(data, sala):
            if inicio > cursor:
                janelas.append((cursor, inicio))
            cursor = max(cursor, fim)
        if cursor < FECHAMENTO:
            janelas.append((cursor, FECHAMENTO))
        return janelas

    def remover(self, id: str) -> None:
        if not self.existe(id):
            raise EventoInexistente(id)
        del self._eventos[id.casefold()]

    def listar(self, data: str | None = None) -> list[Evento]:
        selecionados = [e for e in self._eventos.values() if data is None or e.data == data]
        return sorted(selecionados, key=lambda e: (e.data, e.inicio, e.id))
