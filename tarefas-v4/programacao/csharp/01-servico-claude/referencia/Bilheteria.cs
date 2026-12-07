using System.Globalization;

namespace Solucao;

/// <summary>Resultado de um comando de texto.</summary>
public sealed record ResultadoComando(bool Ok, string Mensagem);

/// <summary>Interpreta comandos de texto sobre uma SalaTeatro e emite o fechamento.</summary>
public sealed class Bilheteria
{
    private readonly SalaTeatro _sala;

    public Bilheteria(SalaTeatro sala) => _sala = sala ?? throw new ArgumentNullException(nameof(sala));

    public ResultadoComando Executar(string linha)
    {
        var p = (linha ?? "").Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries);
        try
        {
            var mensagem = (p.Length == 0 ? "" : p[0].ToUpperInvariant(), p.Length) switch
            {
                ("RESERVAR", 3) => "OK " + string.Join(" ", _sala.Reservar(p[1], Inteiro(p[2]))),
                ("RESERVAR", 4) when p[3].Equals("CENTRO", StringComparison.OrdinalIgnoreCase)
                    => "OK " + string.Join(" ", _sala.Reservar(p[1], Inteiro(p[2]), preferirCentro: true)),
                ("ESPECIFICOS", 3) => Ok(Lista(p[2]).Count, () => _sala.ReservarEspecificos(p[1], Lista(p[2]))),
                ("CANCELAR", 2) => $"OK {_sala.Cancelar(p[1])}",
                ("CANCELAR", 3) => $"OK {_sala.Cancelar(p[1], Lista(p[2]))}",
                ("TRANSFERIR", 4) => $"OK {_sala.Transferir(p[1], p[2], Lista(p[3]))}",
                ("BLOQUEAR", 2) => Ok(null, () => _sala.Bloquear(p[1])),
                ("VALOR", 2) => "OK " + _sala.ValorDe(p[1]).ToString("0.00", CultureInfo.InvariantCulture),
                ("LIVRES", 1) => $"OK {_sala.Livres}",
                _ => null,
            };
            return mensagem is null ? new ResultadoComando(false, "ERRO comando") : new ResultadoComando(true, mensagem);
        }
        catch (ArgumentException)
        {
            return new ResultadoComando(false, "ERRO argumento");
        }
        catch (InvalidOperationException)
        {
            return new ResultadoComando(false, "ERRO regra");
        }
    }

    /// <summary>Executa em ordem, pulando linhas vazias e as que começam com '#'.</summary>
    public IReadOnlyList<ResultadoComando> ExecutarTodos(IEnumerable<string> linhas) =>
        linhas.Where(l => !string.IsNullOrWhiteSpace(l) && !l.TrimStart().StartsWith('#')).Select(Executar).ToList();

    /// <summary>Texto do fechamento com as reservas atuais da sala.</summary>
    public string Fechar()
    {
        var reservados = _sala.Capacidade - _sala.Livres - _sala.Bloqueados;
        return Fechamento.Texto(Fechamento.PorCliente(_sala.Reservas()),
                                Fechamento.Ocupacao(reservados, _sala.Capacidade, _sala.Bloqueados));
    }

    private static int Inteiro(string texto) =>
        int.TryParse(texto, NumberStyles.None, CultureInfo.InvariantCulture, out var n)
            ? n : throw new ArgumentException($"quantidade inválida: {texto}");

    private static List<string> Lista(string texto) => texto.Split(',').ToList();

    private static string Ok(int? n, Action acao)
    {
        acao();
        return n is null ? "OK" : $"OK {n}";
    }
}
