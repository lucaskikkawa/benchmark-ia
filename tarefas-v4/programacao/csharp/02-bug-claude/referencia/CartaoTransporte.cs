namespace Solucao;

public enum TipoCartao { Comum, Estudante, Idoso }

public enum Modal { Onibus, Metro }

/// <summary>Movimento do cartão: recarga (Valor positivo) ou passagem (Valor = -cobrado, pode ser 0).</summary>
public sealed record Transacao(DateTime Momento, string Descricao, decimal Valor);

/// <summary>
/// Cartão de transporte com saldo, tarifa por modal e integração.
///
/// Regras:
/// - Recarregar: valor deve ser &gt; 0 e ter no máximo 2 casas decimais (senão ArgumentOutOfRangeException);
///   o saldo resultante não pode passar de SaldoMaximo (senão InvalidOperationException; nada muda).
/// - PagarPassagem: momento anterior ao do último pagamento -> ArgumentException.
///   Integração: se houve um pagamento de tarifa cheia há no máximo JanelaIntegracao (inclusive) e ainda
///   não se usou integração desde ele, paga-se só a diferença max(0, tarifa(modal) - tarifa(modal da cheia)),
///   e a integração daquela tarifa cheia fica usada (no máximo UMA por tarifa cheia). Caso contrário, paga
///   a tarifa cheia do modal, que passa a ser a nova referência.
///   Depois aplica-se o tipo: Estudante paga metade, arredondada a 2 casas com meio centavo para cima
///   (MidpointRounding.AwayFromZero); Idoso paga 0; Comum paga o valor.
///   Se o valor a pagar for maior que o saldo -> InvalidOperationException e NADA muda (nem a integração).
///   Toda passagem paga (mesmo de valor 0) entra no extrato.
/// - Extrato: cópia (instantâneo) das transações, em ordem de ocorrência.
/// </summary>
public sealed class CartaoTransporte
{
    public const decimal TarifaOnibus = 4.45m;
    public const decimal TarifaMetro = 5.20m;
    public const decimal SaldoMaximo = 300m;
    public static readonly TimeSpan JanelaIntegracao = TimeSpan.FromMinutes(120);

    private readonly List<Transacao> _extrato = new();
    private DateTime? _ultimoPagamento;
    private DateTime? _momentoCheia;
    private Modal _modalCheia;
    private bool _integracaoUsada;

    public CartaoTransporte(string numero, TipoCartao tipo)
    {
        if (string.IsNullOrWhiteSpace(numero)) throw new ArgumentException("número inválido", nameof(numero));
        Numero = numero;
        Tipo = tipo;
    }

    public string Numero { get; }
    public TipoCartao Tipo { get; }
    public decimal Saldo { get; private set; }

    // Cópia: quem guardou um extrato antigo não vê transações novas.
    public IReadOnlyList<Transacao> Extrato => _extrato.ToArray();

    public static decimal Tarifa(Modal modal) => modal == Modal.Onibus ? TarifaOnibus : TarifaMetro;

    public void Recarregar(decimal valor, DateTime momento)
    {
        if (valor <= 0 || decimal.Round(valor, 2) != valor) throw new ArgumentOutOfRangeException(nameof(valor));
        // O limite vale para o saldo resultante, não para a recarga isolada.
        if (Saldo + valor > SaldoMaximo) throw new InvalidOperationException("saldo máximo excedido");
        Saldo += valor;
        _extrato.Add(new Transacao(momento, "recarga", valor));
    }

    public decimal PagarPassagem(Modal modal, DateTime momento)
    {
        if (_ultimoPagamento is not null && momento < _ultimoPagamento.Value)
            throw new ArgumentException("momento anterior ao último pagamento", nameof(momento));

        // Calcula sem mexer no estado; só aplica depois de confirmar o saldo.
        var integra = _momentoCheia is not null && !_integracaoUsada
                      && momento - _momentoCheia.Value <= JanelaIntegracao;
        var valor = integra ? Math.Max(0, Tarifa(modal) - Tarifa(_modalCheia)) : Tarifa(modal);
        valor = Tipo switch
        {
            TipoCartao.Estudante => Math.Round(valor / 2, 2, MidpointRounding.AwayFromZero),
            TipoCartao.Idoso => 0m,
            _ => valor,
        };
        if (valor > Saldo) throw new InvalidOperationException("saldo insuficiente");

        if (integra)
        {
            _integracaoUsada = true;
        }
        else
        {
            _momentoCheia = momento;
            _modalCheia = modal;
            _integracaoUsada = false;
        }
        Saldo -= valor;
        _ultimoPagamento = momento;
        _extrato.Add(new Transacao(momento, $"passagem {modal}", -valor));
        return valor;
    }
}
