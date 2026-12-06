namespace Solucao;

public static class AgendaColeta
{
    public static bool EstaAberta(
        DateTime momento,
        IReadOnlyCollection<DayOfWeek> dias,
        TimeOnly abertura,
        TimeOnly fechamento)
    {
        var hora = TimeOnly.FromDateTime(momento);
        return dias.Contains(momento.DayOfWeek) && hora >= abertura && hora < fechamento;
    }
}
