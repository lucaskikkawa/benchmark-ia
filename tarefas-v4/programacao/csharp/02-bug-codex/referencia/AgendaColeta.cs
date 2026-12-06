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
        var dia = momento.DayOfWeek;
        if (abertura <= fechamento)
            return dias.Contains(dia) && hora >= abertura && hora < fechamento;

        var anterior = (DayOfWeek)(((int)dia + 6) % 7);
        return (hora >= abertura && dias.Contains(dia)) ||
               (hora < fechamento && dias.Contains(anterior));
    }
}
