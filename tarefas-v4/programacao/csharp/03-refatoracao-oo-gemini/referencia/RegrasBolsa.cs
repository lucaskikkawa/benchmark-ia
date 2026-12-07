namespace Solucao;

public interface IRegraBolsa
{
    string Nome { get; }
    CategoriaBolsa Categoria { get; }
    bool Exclusiva { get; }
    decimal CalcularPercentual(Candidato candidato);
}

public class RegraMeritoAcademico : IRegraBolsa
{
    public string Nome => "MeritoAcademico";
    public CategoriaBolsa Categoria => CategoriaBolsa.Academica;
    public bool Exclusiva => false;

    public decimal CalcularPercentual(Candidato candidato)
    {
        ArgumentNullException.ThrowIfNull(candidato);
        return candidato.MediaAcademica switch { >= 9.5m => 50m, >= 8.5m => 30m, >= 7.5m => 15m, _ => 0m };
    }
}

public class RegraSocioeconomica : IRegraBolsa
{
    public string Nome => "Socioeconomica";
    public CategoriaBolsa Categoria => CategoriaBolsa.Social;
    public bool Exclusiva => false;

    public decimal CalcularPercentual(Candidato candidato)
    {
        ArgumentNullException.ThrowIfNull(candidato);
        return candidato.RendaPerCapita switch { <= 1500m => 60m, <= 3000m => 35m, <= 4500m => 15m, _ => 0m };
    }
}

public class RegraIrmaoMatriculado : IRegraBolsa
{
    public string Nome => "IrmaoMatriculado";
    public CategoriaBolsa Categoria => CategoriaBolsa.Familiar;
    public bool Exclusiva => false;

    public decimal CalcularPercentual(Candidato candidato)
    {
        ArgumentNullException.ThrowIfNull(candidato);
        return candidato.IrmaosMatriculados <= 0 ? 0m : 10m * Math.Min(candidato.IrmaosMatriculados, 3);
    }
}

public class RegraOlimpiadaCientifica : IRegraBolsa
{
    public string Nome => "OlimpiadaCientifica";
    public CategoriaBolsa Categoria => CategoriaBolsa.Academica;
    public bool Exclusiva => false;

    public decimal CalcularPercentual(Candidato candidato)
    {
        ArgumentNullException.ThrowIfNull(candidato);
        return candidato.MedalhistaOlimpiada ? 25m : 0m;
    }
}

public static class CatalogoRegrasPadrao
{
    public static IReadOnlyList<IRegraBolsa> CriarPadrao() => Array.AsReadOnly(new IRegraBolsa[]
    {
        new RegraMeritoAcademico(),
        new RegraSocioeconomica(),
        new RegraIrmaoMatriculado(),
        new RegraOlimpiadaCientifica(),
    });
}
