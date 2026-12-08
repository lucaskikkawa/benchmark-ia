namespace Solucao;

/// <summary>Regra de pontuação de uma modalidade (Strategy).</summary>
public interface IRegraPontuacao
{
    string Modalidade { get; }
    int PontosMaximos { get; }   // máximo que um time ganha numa partida
    (int Mandante, int Visitante) Pontos(int placarMandante, int placarVisitante);
}

/// <summary>Base para regras com validação comum de placar negativo.</summary>
public abstract class RegraBase : IRegraPontuacao
{
    public abstract string Modalidade { get; }
    public abstract int PontosMaximos { get; }

    public (int Mandante, int Visitante) Pontos(int placarMandante, int placarVisitante)
    {
        ValidarNaoNegativo(placarMandante, placarVisitante);
        return Calcular(placarMandante, placarVisitante);
    }

    protected abstract (int Mandante, int Visitante) Calcular(int placarMandante, int placarVisitante);

    internal static void ValidarNaoNegativo(int placarMandante, int placarVisitante)
    {
        if (placarMandante < 0 || placarVisitante < 0)
            throw new ArgumentOutOfRangeException(nameof(placarMandante), "placar negativo");
    }

    /// <summary>Vitória/empate/derrota com pontos fixos.</summary>
    protected static (int, int) PorResultado(int mandante, int visitante, int vitoria, int empate, int derrota) =>
        mandante > visitante ? (vitoria, derrota) : mandante < visitante ? (derrota, vitoria) : (empate, empate);
}

public sealed class RegraFutebol : RegraBase
{
    public override string Modalidade => "futebol";
    public override int PontosMaximos => 3;
    protected override (int Mandante, int Visitante) Calcular(int m, int v) => PorResultado(m, v, 3, 1, 0);
}

public sealed class RegraHandebol : RegraBase
{
    public const int DiferencaGoleada = 10;

    public override string Modalidade => "handebol";
    public override int PontosMaximos => 3;

    // Vitória por DiferencaGoleada ou mais vale 3; demais vitórias 2, empate 1.
    protected override (int Mandante, int Visitante) Calcular(int m, int v) =>
        Math.Abs(m - v) >= DiferencaGoleada ? PorResultado(m, v, 3, 1, 0) : PorResultado(m, v, 2, 1, 0);
}

public sealed class RegraBasquete : RegraBase
{
    public override string Modalidade => "basquete";
    public override int PontosMaximos => 2;

    protected override (int Mandante, int Visitante) Calcular(int m, int v)
    {
        if (m == v) throw new ArgumentException("basquete não tem empate");
        return m > v ? (2, 1) : (1, 2);
    }
}

public sealed class RegraVolei : RegraBase
{
    public override string Modalidade => "volei";
    public override int PontosMaximos => 3;

    // Placar em sets: vencedor com 3; 3x0/3x1 -> 3 a 0 pontos; 3x2 -> 2 a 1.
    protected override (int Mandante, int Visitante) Calcular(int m, int v)
    {
        if (!((m == 3 && v <= 2) || (v == 3 && m <= 2))) throw new ArgumentException("placar de vôlei inválido");
        var tieBreak = Math.Min(m, v) == 2;
        var (vencedor, perdedor) = tieBreak ? (2, 1) : (3, 0);
        return m == 3 ? (vencedor, perdedor) : (perdedor, vencedor);
    }
}
