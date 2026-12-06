namespace Solucao;

/// <summary>Acumula pontos das partidas segundo uma regra de pontuação.</summary>
public sealed class Campeonato
{
    private readonly IRegraPontuacao _regra;
    private readonly Dictionary<string, int> _pontos = new();

    public Campeonato(IRegraPontuacao regra)
    {
        _regra = regra ?? throw new ArgumentNullException(nameof(regra));
    }

    public void RegistrarPartida(string mandante, int placarMandante, int placarVisitante, string visitante)
    {
        var (a, b) = _regra.Pontos(placarMandante, placarVisitante); // lança antes de mexer no estado
        _pontos[mandante] = _pontos.GetValueOrDefault(mandante) + a;
        _pontos[visitante] = _pontos.GetValueOrDefault(visitante) + b;
    }

    public IReadOnlyList<string> Classificacao() =>
        _pontos.OrderByDescending(kv => kv.Value)
               .ThenBy(kv => kv.Key, StringComparer.Ordinal)
               .Select(kv => $"{kv.Key}: {kv.Value}")
               .ToList();
}
