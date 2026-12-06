from datetime import timedelta


class CalendarioColetas:
    def __init__(self, dias_semana=(0, 1, 2, 3, 4), feriados=()):
        self._dias = frozenset(dias_semana)
        if not self._dias or not self._dias.issubset(range(7)):
            raise ValueError('dias da semana inválidos')
        self._feriados = frozenset(feriados)

    def disponivel(self, dia):
        return dia.weekday() in self._dias and dia not in self._feriados

    def proxima(self, dia):
        while not self.disponivel(dia):
            dia += timedelta(days=1)
        return dia

    def entre(self, inicio, fim):
        datas = []
        for deslocamento in range((fim - inicio).days + 1):
            dia = inicio + timedelta(days=deslocamento)
            if self.disponivel(dia):
                datas.append(dia)
        return datas


def proxima_coleta(dia, feriados=()):
    return CalendarioColetas(feriados=feriados).proxima(dia)


def datas_de_coleta(inicio, fim, feriados=()):
    return CalendarioColetas(feriados=feriados).entre(inicio, fim)
