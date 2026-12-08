namespace Solucao;

public record DiferencaEstoque(string Sku, int Livre, int Reservado, int Confirmado);

public record PassoReserva(
    int Indice,
    string Tipo,
    string Codigo,
    IReadOnlyList<DiferencaEstoque> Diferencas);

public record AuditoriaReserva(
    int? Falha,
    IReadOnlyList<LinhaEstoque> Antes,
    IReadOnlyList<LinhaEstoque> Depois,
    IReadOnlyList<DiferencaEstoque> Diferencas,
    IReadOnlyList<PassoReserva> Passos);

public sealed class RevisaoDivergenteException : InvalidOperationException { }

public static class LoteReservas
{
    public static bool ValidaForma(OperacaoReserva operacao) =>
        operacao switch
        {
            { Tipo: "reservar" or "alterar", Itens: not null } => true,
            { Tipo: "cancelar" or "confirmar", Itens: null } => true,
            _ => false,
        };

    public static int? PrimeiraFalha(
        IReadOnlyList<OperacaoReserva> operacoes,
        Func<OperacaoReserva, bool> executar)
    {
        for (int indice = 0; indice < operacoes.Count; indice++)
        {
            var operacao = operacoes[indice];
            if (!ValidaForma(operacao) || !executar(operacao))
                return indice;
        }

        return null;
    }


    public static bool Equivalentes(
        IReadOnlyList<OperacaoReserva> anteriores, IReadOnlyList<OperacaoReserva> novas)
    {
        if (anteriores.Count != novas.Count)
            return false;

        for (int i = 0; i < anteriores.Count; i++)
        {
            var anterior = anteriores[i];
            var nova = novas[i];
            if (anterior.Tipo != nova.Tipo || anterior.Codigo != nova.Codigo)
                return false;

            if (anterior.Itens is null || nova.Itens is null)
            {
                if (anterior.Itens is not null || nova.Itens is not null)
                    return false;
            }
            else if (!anterior.Itens.OrderBy(p => p.Key, StringComparer.Ordinal)
                .SequenceEqual(nova.Itens.OrderBy(p => p.Key, StringComparer.Ordinal)))
            {
                return false;
            }
        }

        return true;
    }


    public static bool ValidarReenvio(IReadOnlyList<OperacaoReserva>? anteriores,
        IReadOnlyList<OperacaoReserva> novas, long? esperada, long atual)
    {
        if (esperada < 0) throw new ArgumentOutOfRangeException(nameof(esperada));
        if (anteriores is not null)
        {
            if (!Equivalentes(anteriores, novas))
                throw new InvalidOperationException("Payload divergente para a chave.");
            return true;
        }
        if (esperada is long revisao && revisao != atual)
            throw new RevisaoDivergenteException();

        return false;
    }

    internal static IReadOnlyList<OperacaoReserva> Fotografar(IReadOnlyList<OperacaoReserva> operacoes) =>
        operacoes.Select(operacao => operacao with
        {
            Itens = operacao.Itens is null
                ? null
                : new Dictionary<string, int>(operacao.Itens, StringComparer.Ordinal),
        }).ToArray();

    internal static AuditoriaReserva GerarAuditoria(
        int? falha,
        IReadOnlyList<LinhaEstoque> antes,
        IReadOnlyList<LinhaEstoque> projetado,
        IReadOnlyList<PassoReserva> passos)
    {
        if (falha is not null)
        {
            return new AuditoriaReserva(
                falha,
                antes,
                antes,
                Array.Empty<DiferencaEstoque>(),
                Array.Empty<PassoReserva>());
        }

        return new AuditoriaReserva(
            null,
            antes,
            projetado,
            RelatorioReservas.Comparar(antes, projetado),
            passos);
    }
}
