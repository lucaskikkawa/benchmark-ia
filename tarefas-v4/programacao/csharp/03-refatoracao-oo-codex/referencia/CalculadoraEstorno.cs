namespace Solucao;

public class CalculadoraEstorno
{
    private readonly RegistroPoliticas _registro;

    public CalculadoraEstorno()
        : this([])
    {
    }

    public CalculadoraEstorno(IEnumerable<IPoliticaEstorno> politicasAdicionais)
        : this(politicasAdicionais, new Dictionary<string, string>())
    {
    }

    public CalculadoraEstorno(IEnumerable<IPoliticaEstorno> politicasAdicionais,
        IReadOnlyDictionary<string, string> aliases)
    {
        IPoliticaEstorno[] padrao =
        [
            new PoliticaPix(),
            new PoliticaCartao(),
            new PoliticaVale(),
        ];

        _registro = new RegistroPoliticas(padrao.Concat(politicasAdicionais), aliases);
    }

    public long Calcular(string meio, long valorProduto, long frete, bool falhaDaLoja = false) =>
        Calcular(meio, valorProduto, frete, falhaDaLoja, null);

    public long Calcular(string meio, long valorProduto, long frete, bool falhaDaLoja, long? tetoCentavos)
    {
        ArgumentOutOfRangeException.ThrowIfNegative(valorProduto);
        ArgumentOutOfRangeException.ThrowIfNegative(frete);

        if (tetoCentavos is long teto)
            ArgumentOutOfRangeException.ThrowIfNegative(teto);

        var meioResolvido = _registro.Resolver(meio);
        var solicitado = meioResolvido.Politica.Calcular(valorProduto, frete, falhaDaLoja);
        if (solicitado < 0)
            throw new InvalidOperationException("A política retornou estorno negativo.");

        return ComTeto(solicitado, tetoCentavos);
    }

    internal static long ComTeto(long solicitado, long? tetoCentavos) =>
        tetoCentavos is long teto ? Math.Min(solicitado, teto) : solicitado;

    // O resultado por pedido conserva a chave canônica para que aliases
    // distintos da mesma política sejam consolidados no mesmo grupo.
    public CalculoPreparado Preparar(PedidoEstorno pedido)
    {
        if (pedido.Produto < 0 || pedido.Frete < 0 || pedido.Teto < 0)
            return new CalculoPreparado(pedido.Id, null, 0, "valor");

        if (!_registro.TentarResolver(pedido.Meio, out var meio))
            return new CalculoPreparado(pedido.Id, null, 0, "meio");

        var solicitado = meio.Politica.Calcular(pedido.Produto, pedido.Frete, pedido.FalhaDaLoja);
        if (solicitado < 0)
            return new CalculoPreparado(pedido.Id, meio.Chave, 0, "politica");

        var elegivel = ComTeto(solicitado, pedido.Teto);
        return new CalculoPreparado(pedido.Id, meio.Chave, elegivel, null);
    }

    public RelatorioEstornos CalcularLote(IEnumerable<PedidoEstorno> pedidos, long saldo)
    {

        return LoteEstornos.Distribuir(pedidos.Select(Preparar), saldo);
    }

    public RelatorioComLimites CalcularLoteComLimites(
        IEnumerable<PedidoEstorno> pedidos, long saldo, IReadOnlyDictionary<string, long> limitesPorMeio)
    {
        var canonicos = PrepararLimites(saldo, limitesPorMeio);
        return LoteEstornos.DistribuirComLimites(pedidos.Select(Preparar), saldo, canonicos);
    }

    public RelatorioComLimites CalcularLotePrioritario(
        IEnumerable<PedidoPrioritario> pedidos, long saldo, IReadOnlyDictionary<string, long> limitesPorMeio)
    {
        var canonicos = PrepararLimites(saldo, limitesPorMeio);
        var calculos = pedidos.Select(p => new CalculoPrioritario(Preparar(p.Pedido), p.Prioridade));
        return LoteEstornos.DistribuirPrioritario(calculos, saldo, canonicos);
    }

    private Dictionary<string, long> PrepararLimites(long saldo, IReadOnlyDictionary<string, long> limitesPorMeio)
    {
        var canonicos = new Dictionary<string, long>(StringComparer.Ordinal);
        ArgumentOutOfRangeException.ThrowIfNegative(saldo);
        foreach (var valor in limitesPorMeio.Values)
            ArgumentOutOfRangeException.ThrowIfNegative(valor);

        foreach (var (meio, limite) in limitesPorMeio)
        {
            var chave = _registro.Resolver(meio).Chave;
            if (!canonicos.TryGetValue(chave, out var atual) || limite < atual)
                canonicos[chave] = limite;
        }

        return canonicos;
    }
}
