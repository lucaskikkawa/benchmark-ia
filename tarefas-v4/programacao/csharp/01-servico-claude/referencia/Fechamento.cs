using System.Globalization;
using System.Text;

namespace Solucao;

/// <summary>Uma linha do fechamento: cliente (chave normalizada), quantidade de assentos e valor.</summary>
public sealed record LinhaFechamento(string Cliente, int Assentos, decimal Valor);

/// <summary>Fechamento do caixa a partir de um instantâneo das reservas (não conhece a sala).</summary>
public static class Fechamento
{
    /// <summary>Só clientes com assentos; Valor = SalaTeatro.ValorDos; ordem: valor desc, cliente (ordinal).</summary>
    public static IReadOnlyList<LinhaFechamento> PorCliente(IReadOnlyDictionary<string, IReadOnlyList<string>> reservas)
    {
        ArgumentNullException.ThrowIfNull(reservas);
        return reservas
            .Where(par => par.Value.Count > 0)
            .Select(par => new LinhaFechamento(par.Key, par.Value.Count, SalaTeatro.ValorDos(par.Value)))
            .OrderByDescending(l => l.Valor)
            .ThenBy(l => l.Cliente, StringComparer.Ordinal)
            .ToList();
    }

    /// <summary>100 * reservados / (capacidade - bloqueados), 1 casa, meio para cima; sem assentos úteis -> 0.</summary>
    public static decimal Ocupacao(int reservados, int capacidade, int bloqueados)
    {
        ArgumentOutOfRangeException.ThrowIfNegative(reservados);
        ArgumentOutOfRangeException.ThrowIfNegative(bloqueados);
        ArgumentOutOfRangeException.ThrowIfLessThan(capacidade, reservados + bloqueados);
        var uteis = capacidade - bloqueados;
        return uteis == 0 ? 0m : Math.Round(100m * reservados / uteis, 1, MidpointRounding.AwayFromZero);
    }

    /// <summary>"CLIENTE;N;0.00" por linha, depois "TOTAL;N;0.00" e "OCUPACAO;0.0%", cada uma com "\n".</summary>
    public static string Texto(IReadOnlyList<LinhaFechamento> linhas, decimal ocupacao)
    {
        var inv = CultureInfo.InvariantCulture;
        var texto = new StringBuilder();
        foreach (var l in linhas) texto.Append($"{l.Cliente};{l.Assentos};{l.Valor.ToString("0.00", inv)}\n");
        texto.Append($"TOTAL;{linhas.Sum(l => l.Assentos)};{linhas.Sum(l => l.Valor).ToString("0.00", inv)}\n");
        texto.Append($"OCUPACAO;{ocupacao.ToString("0.0", inv)}%\n");
        return texto.ToString();
    }
}
