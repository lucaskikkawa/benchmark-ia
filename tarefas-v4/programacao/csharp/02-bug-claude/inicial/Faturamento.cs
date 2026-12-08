namespace Solucao;

/// <summary>Resumo de um mês civil de um extrato.</summary>
public sealed record ResumoMensal(int Passagens, decimal Gasto, decimal Estornos, decimal Recargas);

/// <summary>
/// Faturamento a partir das transações (sem estado). Cada transação conta no mês do SEU momento.
/// - Passagens: quantas transações de passagem (Descricao começando com "passagem"), inclusive de valor 0.
/// - Estornos: soma dos valores das transações "estorno" (positivos).
/// - Gasto: soma do que foi cobrado nas passagens do mês (−Valor) menos Estornos do mês (pode ser negativo).
/// - Recargas: soma das transações "recarga".
/// mes fora de 1..12 -> ArgumentOutOfRangeException.
/// </summary>
public static class Faturamento
{
    public static ResumoMensal Resumo(IEnumerable<Transacao> transacoes, int ano, int mes)
    {
        ArgumentNullException.ThrowIfNull(transacoes);
        ArgumentOutOfRangeException.ThrowIfLessThan(mes, 1);
        ArgumentOutOfRangeException.ThrowIfGreaterThan(mes, 12);
        var doMes = transacoes.Where(t => t.Momento.Year == ano && t.Momento.Month == mes).ToList();
        var passagens = doMes.Where(t => t.Descricao.StartsWith("passagem", StringComparison.Ordinal)).ToList();
        var estornos = doMes.Where(t => t.Descricao == "estorno").Sum(t => t.Valor);
        return new ResumoMensal(passagens.Count(t => t.Valor < 0), -passagens.Sum(t => t.Valor) + estornos, estornos,
                                doMes.Where(t => t.Descricao == "recarga").Sum(t => t.Valor));
    }
}
