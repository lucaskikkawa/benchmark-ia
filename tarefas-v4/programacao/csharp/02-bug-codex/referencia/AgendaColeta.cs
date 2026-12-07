namespace Solucao;

public static class AgendaColeta
{
    private static readonly IReadOnlyDictionary<DateOnly, (TimeOnly Abertura, TimeOnly Fechamento)>
        SemExcecoes = new Dictionary<DateOnly, (TimeOnly, TimeOnly)>();

    public static bool EstaAberta(DateTime momento, IReadOnlyCollection<DayOfWeek> dias,
        TimeOnly abertura, TimeOnly fechamento) =>
        EstaAberta(momento, dias, abertura, fechamento, SemExcecoes, []);

    public static bool EstaAberta(DateTime momento, IReadOnlyCollection<DayOfWeek> dias,
        TimeOnly abertura, TimeOnly fechamento,
        IReadOnlyDictionary<DateOnly, (TimeOnly Abertura, TimeOnly Fechamento)> excecoes,
        IReadOnlyCollection<DateOnly> bloqueios)
    {
        var dia = DateOnly.FromDateTime(momento);
        var horario = TimeOnly.FromDateTime(momento);
        return TrechosDoDia(dia, dias, abertura, fechamento, excecoes, bloqueios)
            .Any(trecho => Janelas.Contem(trecho, horario.Ticks));
    }

    public static IReadOnlyList<Trecho> TrechosDoDia(DateOnly dia, IReadOnlyCollection<DayOfWeek> dias,
        TimeOnly abertura, TimeOnly fechamento,
        IReadOnlyDictionary<DateOnly, (TimeOnly Abertura, TimeOnly Fechamento)> excecoes,
        IReadOnlyCollection<DateOnly> bloqueios)
    {
        if (bloqueios.Contains(dia))
            return [];

        // A regra semanal cíclica continua definida antes da primeira data
        // representável. A exceção e o bloqueio exigem uma data real.
        var padrao = (abertura, fechamento);
        var hoje = Selecionar(dia, dia.DayOfWeek, dias, padrao, excecoes, bloqueios);
        var ontem = Selecionar(
            dia == DateOnly.MinValue ? null : dia.AddDays(-1),
            (DayOfWeek)(((int)dia.DayOfWeek + 6) % 7), dias, padrao, excecoes, bloqueios);

        var trechos = new List<Trecho>();
        if (hoje is { } atual && Janelas.NoDia(atual.Abertura, atual.Fechamento) is Trecho diurno)
            trechos.Add(diurno);
        if (ontem is { } anterior && Janelas.Continuacao(anterior.Abertura, anterior.Fechamento) is Trecho noturno)
            trechos.Add(noturno);

        return Janelas.Unir(trechos);
    }

    private static (TimeOnly Abertura, TimeOnly Fechamento)? Selecionar(
        DateOnly? data, DayOfWeek semana, IReadOnlyCollection<DayOfWeek> dias,
        (TimeOnly Abertura, TimeOnly Fechamento) padrao,
        IReadOnlyDictionary<DateOnly, (TimeOnly Abertura, TimeOnly Fechamento)> excecoes,
        IReadOnlyCollection<DateOnly> bloqueios)
    {
        if (data is DateOnly dia)
        {
            if (bloqueios.Contains(dia))
                return null;
            if (excecoes.TryGetValue(dia, out var excecao))
                return excecao;
        }

        return dias.Contains(semana) ? padrao : null;
    }
}
