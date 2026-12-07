namespace Solucao;

public readonly record struct Trecho(long Inicio, long Fim);

public static class Janelas
{
    public static Trecho? NoDia(TimeOnly abertura, TimeOnly fechamento)
    {
        if (abertura == fechamento)
            return null;

        return new Trecho(abertura.Ticks,
            fechamento > abertura ? fechamento.Ticks : TimeSpan.TicksPerDay);
    }

    public static Trecho? Continuacao(TimeOnly abertura, TimeOnly fechamento)
    {
        if (abertura <= fechamento || fechamento.Ticks == 0)
            return null;

        return new Trecho(0, fechamento.Ticks);
    }

    public static IReadOnlyList<Trecho> Unir(IEnumerable<Trecho> trechos)
    {
        var ordenados = trechos.OrderBy(trecho => trecho.Inicio).ThenBy(trecho => trecho.Fim);
        var uniao = new List<Trecho>();

        foreach (var trecho in ordenados)
        {
            if (uniao.Count == 0 || trecho.Inicio > uniao[^1].Fim)
            {
                uniao.Add(trecho);
                continue;
            }

            var anterior = uniao[^1];
            uniao[^1] = new Trecho(anterior.Inicio, Math.Max(anterior.Fim, trecho.Fim));
        }

        return uniao;
    }

    public static bool Contem(Trecho trecho, long tick) =>
        trecho.Inicio <= tick && tick < trecho.Fim;

    public static bool Cabe(Trecho livre, Trecho pedido) =>
        livre.Inicio <= pedido.Inicio && pedido.Fim <= livre.Fim;

    public static IReadOnlyList<Trecho> Subtrair(IEnumerable<Trecho> abertos, IEnumerable<Trecho> ocupados)
    {
        var indisponiveis = Unir(ocupados);
        var livres = new List<Trecho>();

        foreach (var aberto in Unir(abertos))
        {
            // A cada trecho ocupado, o cursor delimita o início ainda livre.
            var cursor = aberto.Inicio;
            foreach (var ocupado in indisponiveis)
            {
                if (ocupado.Fim <= cursor)
                    continue;
                if (ocupado.Inicio >= aberto.Fim)
                    break;

                if (cursor < ocupado.Inicio)
                    livres.Add(new Trecho(cursor, ocupado.Inicio));

                cursor = Math.Max(cursor, ocupado.Fim);
                if (cursor >= aberto.Fim)
                    break;
            }

            if (cursor < aberto.Fim)
                livres.Add(new Trecho(cursor, aberto.Fim));
        }

        return livres;
    }
}
