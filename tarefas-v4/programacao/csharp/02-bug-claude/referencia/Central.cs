namespace Solucao;

/// <summary>Resultado de uma passagem pela central: Ok com o valor cobrado, ou Erro "recusada"/"invalida".</summary>
public sealed record ResultadoPassagem(bool Ok, decimal Valor, string? Erro);

/// <summary>
/// Central que administra vários cartões.
/// - Números normalizados com Trim() (" 001 " e "001" são o mesmo cartão); vazio -> ArgumentException.
/// - Emitir(numero, tipo): número já emitido -> InvalidOperationException.
/// - Cartao(numero): o cartão; não emitido -> KeyNotFoundException.
/// - Passar(numero, modal, momento): chama PagarPassagem; InvalidOperationException vira
///   (false, 0, "recusada") e ArgumentException vira (false, 0, "invalida"); sucesso: (true, valor, null).
///   Cartão não emitido -> KeyNotFoundException (não é traduzido).
/// - RelatorioMes(ano, mes): (numero, gasto do mês) de TODOS os cartões emitidos, por gasto decrescente e
///   depois número (ordinal).
/// - TotalPorTipo(ano, mes): soma dos gastos do mês por tipo, com os 3 tipos sempre presentes.
/// </summary>
public sealed class Central
{
    private readonly Dictionary<string, CartaoTransporte> _cartoes = new(StringComparer.Ordinal);

    private static string Chave(string numero) =>
        string.IsNullOrWhiteSpace(numero) ? throw new ArgumentException("número inválido", nameof(numero)) : numero.Trim();

    public CartaoTransporte Emitir(string numero, TipoCartao tipo)
    {
        var chave = Chave(numero);
        if (_cartoes.ContainsKey(chave)) throw new InvalidOperationException($"cartão {chave} já emitido");
        return _cartoes[chave] = new CartaoTransporte(chave, tipo);
    }

    public CartaoTransporte Cartao(string numero) =>
        _cartoes.TryGetValue(Chave(numero), out var c) ? c : throw new KeyNotFoundException(numero);

    public ResultadoPassagem Passar(string numero, Modal modal, DateTime momento)
    {
        var cartao = Cartao(numero);
        try
        {
            return new ResultadoPassagem(true, cartao.PagarPassagem(modal, momento), null);
        }
        catch (InvalidOperationException)
        {
            return new ResultadoPassagem(false, 0m, "recusada");
        }
        catch (ArgumentException)
        {
            return new ResultadoPassagem(false, 0m, "invalida");
        }
    }

    public IReadOnlyList<(string Numero, decimal Gasto)> RelatorioMes(int ano, int mes) =>
        _cartoes.Values.Select(c => (c.Numero, Faturamento.Resumo(c.Extrato, ano, mes).Gasto))
            .OrderByDescending(x => x.Gasto).ThenBy(x => x.Numero, StringComparer.Ordinal).ToList();

    public IReadOnlyDictionary<TipoCartao, decimal> TotalPorTipo(int ano, int mes)
    {
        var total = Enum.GetValues<TipoCartao>().ToDictionary(t => t, _ => 0m);
        foreach (var c in _cartoes.Values) total[c.Tipo] += Faturamento.Resumo(c.Extrato, ano, mes).Gasto;
        return total;
    }
}
