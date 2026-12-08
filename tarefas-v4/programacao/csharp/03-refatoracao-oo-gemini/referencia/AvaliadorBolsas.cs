namespace Solucao;

public class AvaliadorBolsas
{
    private readonly record struct RegraRegistrada(IRegraBolsa Regra, string NomeNormalizado);

    private readonly RegraRegistrada[] _regras;
    private readonly CombinadorDescontos _combinador;

    public AvaliadorBolsas(
        IEnumerable<IRegraBolsa> regras,
        PoliticaCombinacao politica = PoliticaCombinacao.SomaComTeto,
        decimal tetoPercentual = 100m,
        IReadOnlyDictionary<CategoriaBolsa, decimal>? tetosPorCategoria = null,
        decimal mensalidadeMinima = 0m,
        IReadOnlyCollection<(CategoriaBolsa A, CategoriaBolsa B)>? categoriasIncompativeis = null)
    {
        ArgumentNullException.ThrowIfNull(regras);
        _combinador = new CombinadorDescontos(new(politica, tetoPercentual, tetosPorCategoria, mensalidadeMinima, categoriasIncompativeis));

        List<RegraRegistrada> copia = [];
        HashSet<string> vistos = new(StringComparer.OrdinalIgnoreCase);
        foreach (var regra in regras)
        {
            if (regra is null) throw new ArgumentException("Regra não pode ser nula.", nameof(regras));
            if (!Enum.IsDefined(regra.Categoria)) throw new ArgumentException($"Categoria inválida na regra '{regra.Nome}'.", nameof(regras));
            string nomeNorm = NormalizadorBolsa.NormalizarNome(regra.Nome);
            if (!vistos.Add(nomeNorm)) throw new ArgumentException($"Regra duplicada: '{nomeNorm}'.", nameof(regras));
            copia.Add(new(regra, nomeNorm));
        }
        _regras = copia.ToArray();
    }

    public static AvaliadorBolsas CriarPadrao(
        PoliticaCombinacao politica = PoliticaCombinacao.SomaComTeto,
        decimal tetoPercentual = 80m,
        IReadOnlyDictionary<CategoriaBolsa, decimal>? tetosPorCategoria = null,
        decimal mensalidadeMinima = 0m,
        IReadOnlyCollection<(CategoriaBolsa A, CategoriaBolsa B)>? categoriasIncompativeis = null) =>
        new(CatalogoRegrasPadrao.CriarPadrao(), politica, tetoPercentual, tetosPorCategoria, mensalidadeMinima, categoriasIncompativeis);

    public ResultadoAvaliacao Avaliar(Candidato candidato, decimal mensalidadeBase)
    {
        var candNorm = NormalizadorBolsa.ValidarCandidato(candidato);
        if (mensalidadeBase < 0m) throw new ArgumentOutOfRangeException(nameof(mensalidadeBase));

        List<ElegibilidadeRegra> elegiveis = new(_regras.Length);
        foreach (var item in _regras)
        {
            decimal pct = item.Regra.CalcularPercentual(candNorm);
            if (pct < 0m || pct > 100m)
                throw new InvalidOperationException($"Regra '{item.NomeNormalizado}' retornou percentual inválido: {pct}.");
            if (pct > 0m) elegiveis.Add(new(item.NomeNormalizado, item.Regra.Categoria, item.Regra.Exclusiva, pct));
        }

        var calculo = _combinador.Consolidar(elegiveis, mensalidadeBase);
        return new(candNorm.Nome, mensalidadeBase, calculo.PercentualTotal, calculo.ValorFinal, calculo.RegrasAplicadas);
    }

    public IReadOnlyList<ResultadoAvaliacao> AvaliarLote(IEnumerable<Candidato> candidatos, decimal mensalidadeBase)
    {
        ArgumentNullException.ThrowIfNull(candidatos);
        if (mensalidadeBase < 0m) throw new ArgumentOutOfRangeException(nameof(mensalidadeBase));
        return candidatos
            .Select(c => Avaliar(c, mensalidadeBase))
            .OrderBy(r => r.ValorFinal)
            .ThenByDescending(r => r.PercentualTotal)
            .ThenBy(r => r.RegrasAplicadas.Count)
            .ThenBy(r => r.NomeCandidato, StringComparer.Ordinal)
            .ToList()
            .AsReadOnly();
    }

    public ResultadoOrcamento AlocarComOrcamento(
        IEnumerable<Candidato> candidatos,
        decimal mensalidadeBase,
        decimal orcamentoMaximo,
        bool permitirConcessaoParcial = false)
    {
        ArgumentNullException.ThrowIfNull(candidatos);
        if (mensalidadeBase < 0m) throw new ArgumentOutOfRangeException(nameof(mensalidadeBase));
        if (orcamentoMaximo < 0m) throw new ArgumentOutOfRangeException(nameof(orcamentoMaximo));

        var avaliacoes = AvaliarLote(candidatos, mensalidadeBase);
        decimal orcamentoTotal = Math.Round(orcamentoMaximo, 2, MidpointRounding.AwayFromZero);
        decimal baseArred = Math.Round(mensalidadeBase, 2, MidpointRounding.AwayFromZero);
        decimal saldo = orcamentoTotal;
        int concedidas = 0, recusadas = 0;
        List<AlocacaoCandidato> alocacoes = new(avaliacoes.Count);

        foreach (var av in avaliacoes)
        {
            decimal descNec = Math.Max(0m, Math.Round(mensalidadeBase - av.ValorFinal, 2, MidpointRounding.AwayFromZero));
            if (descNec == 0m)
            {
                alocacoes.Add(new(av, false, 0m, av.ValorFinal));
                recusadas++;
            }
            else if (descNec <= saldo)
            {
                saldo -= descNec;
                alocacoes.Add(new(av, true, descNec, av.ValorFinal));
                concedidas++;
            }
            else if (permitirConcessaoParcial && saldo > 0m)
            {
                decimal parcial = saldo;
                saldo = 0m;
                alocacoes.Add(new(av, true, parcial, baseArred - parcial));
                concedidas++;
            }
            else
            {
                alocacoes.Add(new(av, false, 0m, baseArred));
                recusadas++;
            }
        }
        return new(orcamentoTotal, orcamentoTotal - saldo, saldo, concedidas, recusadas, alocacoes.AsReadOnly());
    }
}
