namespace Solucao;

public enum PoliticaCombinacao
{
    MaiorDesconto,
    SomaComTeto,
    CascataComTeto
}

public record Candidato(
    string Nome,
    decimal MediaAcademica,
    decimal RendaPerCapita,
    int IrmaosMatriculados,
    bool MedalhistaOlimpiada);

public record DescontoAplicado(string NomeRegra, decimal Percentual);

public record ResultadoAvaliacao(
    string NomeCandidato,
    decimal MensalidadeBase,
    decimal PercentualTotal,
    decimal ValorFinal,
    IReadOnlyList<DescontoAplicado> RegrasAplicadas);

public interface IRegraBolsa
{
    string Nome { get; }
    decimal CalcularPercentual(Candidato candidato);
}

public class RegraMeritoAcademico : IRegraBolsa
{
    public string Nome => "MeritoAcademico";

    public decimal CalcularPercentual(Candidato candidato)
    {
        if (candidato.MediaAcademica >= 9.5m) return 50m;
        if (candidato.MediaAcademica >= 8.5m) return 30m;
        if (candidato.MediaAcademica >= 7.5m) return 15m;
        return 0m;
    }
}

public class RegraSocioeconomica : IRegraBolsa
{
    public string Nome => "Socioeconomica";

    public decimal CalcularPercentual(Candidato candidato)
    {
        if (candidato.RendaPerCapita <= 1500m) return 60m;
        if (candidato.RendaPerCapita <= 3000m) return 35m;
        if (candidato.RendaPerCapita <= 4500m) return 15m;
        return 0m;
    }
}

public class RegraIrmaoMatriculado : IRegraBolsa
{
    public string Nome => "IrmaoMatriculado";

    public decimal CalcularPercentual(Candidato candidato) =>
        10m * Math.Min(candidato.IrmaosMatriculados, 3);
}

public class RegraOlimpiadaCientifica : IRegraBolsa
{
    public string Nome => "OlimpiadaCientifica";

    public decimal CalcularPercentual(Candidato candidato) =>
        candidato.MedalhistaOlimpiada ? 25m : 0m;
}

public class AvaliadorBolsas
{
    private readonly IReadOnlyList<IRegraBolsa> _regras;
    private readonly PoliticaCombinacao _politica;
    private readonly decimal _tetoPercentual;

    public AvaliadorBolsas(
        IEnumerable<IRegraBolsa> regras,
        PoliticaCombinacao politica = PoliticaCombinacao.SomaComTeto,
        decimal tetoPercentual = 100m)
    {
        ArgumentNullException.ThrowIfNull(regras);
        if (tetoPercentual < 0m || tetoPercentual > 100m)
        {
            throw new ArgumentOutOfRangeException(nameof(tetoPercentual), "Teto percentual deve estar entre 0 e 100.");
        }
        _regras = regras.ToList();
        _politica = politica;
        _tetoPercentual = tetoPercentual;
    }

    public static AvaliadorBolsas CriarPadrao(
        PoliticaCombinacao politica = PoliticaCombinacao.SomaComTeto,
        decimal tetoPercentual = 80m)
    {
        return new AvaliadorBolsas(
            new IRegraBolsa[]
            {
                new RegraMeritoAcademico(),
                new RegraSocioeconomica(),
                new RegraIrmaoMatriculado(),
                new RegraOlimpiadaCientifica(),
            },
            politica,
            tetoPercentual);
    }

    public ResultadoAvaliacao Avaliar(Candidato candidato, decimal mensalidadeBase)
    {
        ArgumentNullException.ThrowIfNull(candidato);
        if (string.IsNullOrWhiteSpace(candidato.Nome))
        {
            throw new ArgumentException("Nome do candidato não pode ser vazio.", nameof(candidato));
        }
        if (candidato.MediaAcademica < 0m || candidato.MediaAcademica > 10m)
        {
            throw new ArgumentOutOfRangeException(nameof(candidato), "MediaAcademica deve estar entre 0 e 10.");
        }
        if (candidato.RendaPerCapita < 0m)
        {
            throw new ArgumentOutOfRangeException(nameof(candidato), "RendaPerCapita deve ser >= 0.");
        }
        if (candidato.IrmaosMatriculados < 0)
        {
            throw new ArgumentOutOfRangeException(nameof(candidato), "IrmaosMatriculados deve ser >= 0.");
        }
        if (mensalidadeBase < 0m)
        {
            throw new ArgumentOutOfRangeException(nameof(mensalidadeBase), "Mensalidade base deve ser >= 0.");
        }

        var aplicadas = new List<DescontoAplicado>();
        foreach (var regra in _regras)
        {
            var pct = regra.CalcularPercentual(candidato);
            if (pct < 0m || pct > 100m)
            {
                throw new InvalidOperationException($"Regra '{regra.Nome}' retornou percentual inválido: {pct}.");
            }
            if (pct > 0m)
            {
                aplicadas.Add(new DescontoAplicado(regra.Nome, pct));
            }
        }

        decimal bruto = _politica switch
        {
            PoliticaCombinacao.MaiorDesconto => aplicadas.Count == 0 ? 0m : aplicadas.Max(r => r.Percentual),
            PoliticaCombinacao.SomaComTeto => aplicadas.Sum(r => r.Percentual),
            PoliticaCombinacao.CascataComTeto => CalcularCascata(aplicadas),
            _ => throw new ArgumentOutOfRangeException(nameof(_politica))
        };

        decimal efetivo = Math.Min(bruto, _tetoPercentual);
        decimal percentualTotal = Math.Round(efetivo, 2, MidpointRounding.AwayFromZero);
        decimal valorFinal = Math.Round(
            mensalidadeBase * (1m - percentualTotal / 100m),
            2,
            MidpointRounding.AwayFromZero);

        return new ResultadoAvaliacao(
            candidato.Nome,
            mensalidadeBase,
            percentualTotal,
            valorFinal,
            aplicadas.AsReadOnly());
    }

    private static decimal CalcularCascata(List<DescontoAplicado> aplicadas)
    {
        decimal fatorRestante = 1m;
        foreach (var d in aplicadas)
        {
            fatorRestante *= 1m - d.Percentual / 100m;
        }
        return (1m - fatorRestante) * 100m;
    }
}
