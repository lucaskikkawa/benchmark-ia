namespace Solucao;

/// <summary>Movimento do cartão: recarga (Valor positivo) ou passagem (Valor = -cobrado, pode ser 0).</summary>
public sealed record Transacao(DateTime Momento, string Descricao, decimal Valor);

/// <summary>
/// Cartão de transporte com saldo, tarifa por modal e integração.
///
/// Regras:
/// - Recarregar: valor deve ser &gt; 0 e ter no máximo 2 casas decimais (senão ArgumentOutOfRangeException);
///   o saldo resultante não pode passar de SaldoMaximo (senão InvalidOperationException; nada muda).
/// - PagarPassagem: momento anterior ao do último pagamento -> ArgumentException.
///   Integração: se houve um pagamento de tarifa cheia há no máximo JanelaIntegracao (inclusive), ainda
///   não se usou integração desde ele E o modal atual é DIFERENTE do modal da tarifa cheia, paga-se só a
///   diferença max(0, tarifa(modal) - tarifa(modal da cheia)), e a integração daquela tarifa cheia fica
///   usada (no máximo UMA por tarifa cheia). Caso contrário, paga a tarifa cheia do modal, que passa a ser
///   a nova referência.
///   Catraca duplicada: mesmo modal da passagem anterior (a última paga e não estornada) e momento a menos
///   de 1 minuto dela (&lt; IntervaloMinimoMesmoModal) -> InvalidOperationException e nada muda (verificado depois
///   do ArgumentException e antes do saldo).
///   Tarifa cheia = Tarifario.TarifaCheia(modal, momento) (desconto da madrugada); integrações não mudam.
///   Depois: valor = Tarifario.AplicarTipo(valor, Tipo, passagens já pagas no mesmo dia civil — todas contam,
///   inclusive as de valor 0).
///   Se o valor a pagar for maior que o saldo -> InvalidOperationException e NADA muda (nem a integração).
///   Toda passagem paga (mesmo de valor 0) entra no extrato.
/// - EstornarUltimaPassagem: desfaz a passagem mais recente se momento - momento dela &lt;= JanelaEstorno
///   (inclusive): devolve o valor ao saldo (pode passar de SaldoMaximo), registra Transacao "estorno" com
///   Valor = +valor e volta TODO o estado (integração, último pagamento, contagem diária do estudante) ao
///   que era antes dela. Só a mais recente e uma única vez: sem passagem estornável ou fora da janela ->
///   InvalidOperationException; momento anterior ao da passagem -> ArgumentException. Retorna o valor.
/// - Extrato: cópia (instantâneo) das transações, em ordem de ocorrência.
/// - GastoNoMes(ano, mes) = Faturamento.Resumo(Extrato, ano, mes).Gasto.
/// </summary>
public sealed class CartaoTransporte
{
    public const decimal SaldoMaximo = 300m;
    public static readonly TimeSpan JanelaIntegracao = TimeSpan.FromMinutes(120);
    public static readonly TimeSpan JanelaEstorno = TimeSpan.FromMinutes(10);
    public static readonly TimeSpan IntervaloMinimoMesmoModal = TimeSpan.FromMinutes(1);

    // Tudo que uma passagem altera, para o estorno poder voltar exatamente ao anterior.
    private sealed record Estado(DateTime? UltimoPagamento, Modal UltimoModal, DateTime? MomentoCheia, Modal ModalCheia,
                                 bool IntegracaoUsada, DateTime? DiaContagem, int PassagensNoDia);

    private readonly List<Transacao> _extrato = new();
    private Estado _estado = new(null, Modal.Onibus, null, Modal.Onibus, false, null, 0);
    private (Estado Antes, DateTime Momento, decimal Valor)? _estornavel;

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
        var e = _estado;
        if (e.UltimoPagamento is not null && momento < e.UltimoPagamento.Value)
            throw new ArgumentException("momento anterior ao último pagamento", nameof(momento));
        if (e.UltimoPagamento is not null && modal == e.UltimoModal && momento - e.UltimoPagamento.Value < IntervaloMinimoMesmoModal)
            throw new InvalidOperationException("catraca duplicada");

        // Calcula sem mexer no estado; só aplica depois de confirmar o saldo.
        var integra = e.MomentoCheia is not null && !e.IntegracaoUsada && modal != e.ModalCheia
                      && momento - e.MomentoCheia.Value <= JanelaIntegracao;
        var valor = integra
            ? Math.Max(0, Tarifario.Tarifa(modal) - Tarifario.Tarifa(e.ModalCheia))
            : Tarifario.TarifaCheia(modal, momento);
        var passagensHoje = e.DiaContagem == momento.Date ? e.PassagensNoDia : 0;
        valor = Tarifario.AplicarTipo(valor, Tipo, passagensHoje);
        if (valor > Saldo) throw new InvalidOperationException("saldo insuficiente");

        var novo = integra
            ? e with { IntegracaoUsada = true }
            : e with { MomentoCheia = momento, ModalCheia = modal, IntegracaoUsada = false };
        _estornavel = (e, momento, valor);
        _estado = novo with { UltimoPagamento = momento, UltimoModal = modal, DiaContagem = momento.Date, PassagensNoDia = passagensHoje + 1 };
        Saldo -= valor;
        _extrato.Add(new Transacao(momento, $"passagem {modal}", -valor));
        return valor;
    }

    public decimal GastoNoMes(int ano, int mes) => Faturamento.Resumo(_extrato, ano, mes).Gasto;

    public decimal EstornarUltimaPassagem(DateTime momento)
    {
        if (_estornavel is not { } ultima) throw new InvalidOperationException("nenhuma passagem a estornar");
        if (momento < ultima.Momento) throw new ArgumentException("momento anterior à passagem", nameof(momento));
        if (momento - ultima.Momento > JanelaEstorno) throw new InvalidOperationException("fora da janela de estorno");
        _estado = ultima.Antes;
        _estornavel = null;
        Saldo += ultima.Valor;
        _extrato.Add(new Transacao(momento, "estorno", ultima.Valor));
        return ultima.Valor;
    }
}
