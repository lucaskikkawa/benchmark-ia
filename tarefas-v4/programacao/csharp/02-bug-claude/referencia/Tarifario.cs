namespace Solucao;

public enum TipoCartao { Comum, Estudante, Idoso }

public enum Modal { Onibus, Metro }

/// <summary>
/// Tarifas e descontos (sem estado).
/// - Tarifa(modal): TarifaOnibus ou TarifaMetro.
/// - TarifaCheia(modal, momento): na madrugada (momento.TimeOfDay em [00:00, 05:00)) custa 90% da tarifa,
///   arredondada a 2 casas com MidpointRounding.AwayFromZero (4,45 -> 4,01); fora dela, a tarifa.
/// - AplicarTipo(valor, tipo, passagensHoje): Estudante paga metade (2 casas, meio centavo para cima) se
///   passagensHoje (passagens já pagas no mesmo dia civil) &lt; DescontosDiariosEstudante, senão o valor;
///   Idoso paga 0; Comum paga o valor.
/// </summary>
public static class Tarifario
{
    public const decimal TarifaOnibus = 4.45m;
    public const decimal TarifaMetro = 5.20m;
    public const int DescontosDiariosEstudante = 4;
    public static readonly TimeSpan FimMadrugada = TimeSpan.FromHours(5);

    public static decimal Tarifa(Modal modal) => modal == Modal.Onibus ? TarifaOnibus : TarifaMetro;

    // Math.Round padrão é bancário (4,005 -> 4,00); a regra pede meio para cima.
    public static decimal TarifaCheia(Modal modal, DateTime momento) =>
        momento.TimeOfDay < FimMadrugada ? Math.Round(Tarifa(modal) * 0.9m, 2, MidpointRounding.AwayFromZero) : Tarifa(modal);

    public static decimal AplicarTipo(decimal valor, TipoCartao tipo, int passagensHoje) => tipo switch
    {
        TipoCartao.Estudante when passagensHoje < DescontosDiariosEstudante
            => Math.Round(valor / 2, 2, MidpointRounding.AwayFromZero),
        TipoCartao.Idoso => 0m,
        _ => valor,
    };
}
