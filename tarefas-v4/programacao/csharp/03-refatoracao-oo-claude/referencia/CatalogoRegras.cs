namespace Solucao;

/// <summary>Regras de pontuação por modalidade (nome sem diferenciar maiúsculas/minúsculas).</summary>
public sealed class CatalogoRegras
{
    private readonly Dictionary<string, IRegraPontuacao> _regras = new(StringComparer.OrdinalIgnoreCase);

    public static CatalogoRegras Padrao()
    {
        var catalogo = new CatalogoRegras();
        catalogo.Registrar(new RegraFutebol());
        catalogo.Registrar(new RegraVolei());
        catalogo.Registrar(new RegraBasquete());
        catalogo.Registrar(new RegraHandebol());
        return catalogo;
    }

    public void Registrar(IRegraPontuacao regra)
    {
        ArgumentNullException.ThrowIfNull(regra);
        if (!_regras.TryAdd(regra.Modalidade, regra))
            throw new ArgumentException($"modalidade já registrada: {regra.Modalidade}", nameof(regra));
    }

    public IRegraPontuacao Obter(string modalidade) =>
        _regras.TryGetValue(modalidade, out var regra)
            ? regra
            : throw new ArgumentException("modalidade desconhecida: " + modalidade, nameof(modalidade));
}
