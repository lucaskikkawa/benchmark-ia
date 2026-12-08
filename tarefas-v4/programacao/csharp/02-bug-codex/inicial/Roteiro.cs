namespace Solucao;

public readonly record struct Solicitacao(string Id, DateTime Inicio, TimeSpan Duracao);
public readonly record struct Decisao(string Id, string Estado);
public sealed record DiaRoteiro(DateOnly Data, IReadOnlyList<Trecho> Ocupados, IReadOnlyList<Trecho> Livres);
public sealed record PlanoRoteiro(IReadOnlyList<Decisao> Decisoes, IReadOnlyList<DiaRoteiro> Dias);

public static class Roteiro
{
    public static PlanoRoteiro Planejar(IEnumerable<Solicitacao> solicitacoes,
        IReadOnlyCollection<DayOfWeek> dias, TimeOnly abertura, TimeOnly fechamento,
        IReadOnlyDictionary<DateOnly, (TimeOnly Abertura, TimeOnly Fechamento)> excecoes,
        IReadOnlyCollection<DateOnly> bloqueios)
    {
        return Distribuir(solicitacoes,
            data => AgendaColeta.TrechosDoDia(data, dias, abertura, fechamento, excecoes, bloqueios));
    }

    public static PlanoRoteiro Distribuir(IEnumerable<Solicitacao> solicitacoes,
        Func<DateOnly, IReadOnlyList<Trecho>> trechosDoDia)
    {
        var decisoes = new List<Decisao>();
        var calendario = new SortedDictionary<DateOnly, DiaEmPlanejamento>();

        foreach (var solicitacao in solicitacoes)
        {
            var (id, inicio, duracao) = solicitacao;
            var data = DateOnly.FromDateTime(inicio);

            // Solicitações recusadas também tornam o dia visível no plano.

            if (!calendario.TryGetValue(data, out var agenda))
            {
                agenda = new DiaEmPlanejamento(trechosDoDia(data));
                calendario.Add(data, agenda);
            }

            var estado = Classificar(agenda, inicio.TimeOfDay.Ticks, duracao.Ticks);
            decisoes.Add(new Decisao(id, estado));
        }

        var dias = new List<DiaRoteiro>();
        foreach (var (data, agenda) in calendario)
        {
            dias.Add(new DiaRoteiro(data,
                Janelas.Unir(agenda.Ocupados),
                Janelas.Subtrair(agenda.Abertos, agenda.Ocupados)));
        }

        return new PlanoRoteiro(decisoes, dias);
    }


    public static DateTime? PrimeiroLivre(PlanoRoteiro plano, DateTime aPartir, TimeSpan duracao)
    {
        if (duracao <= TimeSpan.Zero || duracao.Ticks > TimeSpan.TicksPerDay)
            return null;

        var diaInicial = DateOnly.FromDateTime(aPartir);
        var horaInicial = aPartir.TimeOfDay.Ticks;
        foreach (var dia in plano.Dias.OrderBy(dia => dia.Data))
        {
            if (dia.Data < diaInicial)
                continue;

            var limite = dia.Data == diaInicial ? horaInicial : 0;
            foreach (var trecho in dia.Livres.OrderBy(trecho => trecho.Inicio))
            {
                var inicio = Math.Min(trecho.Inicio, limite);
                if (trecho.Fim - inicio >= duracao.Ticks)
                {
                    var horario = new TimeOnly(inicio);
                    return dia.Data.ToDateTime(horario, aPartir.Kind);
                }
            }
        }

        return null;
    }

    private static string Classificar(DiaEmPlanejamento agenda, long inicio, long duracao)
    {
        if (duracao <= 0 || duracao >= TimeSpan.TicksPerDay - inicio)
            return "invalida";

        // O fim representa a borda exclusiva, inclusive quando é meia-noite.
        var fim = inicio + duracao;
        var pedido = new Trecho(inicio, fim);
        if (!agenda.Abertos.Any(aberto => Janelas.Cabe(aberto, pedido)))
            return "fechada";

        if (agenda.Ocupados.Any(outro => Sobrepoe(outro, pedido)))
            return "conflito";

        agenda.Ocupados.Add(pedido);
        return "confirmada";
    }

    private static bool Sobrepoe(Trecho a, Trecho b) => a.Inicio <= b.Fim && b.Inicio <= a.Fim;

    private sealed class DiaEmPlanejamento
    {
        public IReadOnlyList<Trecho> Abertos { get; }
        public List<Trecho> Ocupados { get; } = [];

        public DiaEmPlanejamento(IReadOnlyList<Trecho> trechos) =>
            Abertos = Janelas.Unir(trechos);
    }
}
