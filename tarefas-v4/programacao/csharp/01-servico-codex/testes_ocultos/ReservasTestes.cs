using Solucao;

namespace Testes;

public class ReservasTestes
{
    private static Dictionary<string, int> Itens(params (string Sku, int Quantidade)[] itens) =>
        itens.ToDictionary(i => i.Sku, i => i.Quantidade, StringComparer.Ordinal);

    private static ServicoDeReservas Criar() => new(Itens(("B", 3), ("A", 5), ("C", 0)));

    private static OperacaoReserva Reservar(string codigo, params (string, int)[] itens) =>
        new("reservar", codigo, Itens(itens));

    private static OperacaoReserva Alterar(string codigo, params (string, int)[] itens) =>
        new("alterar", codigo, Itens(itens));

    private static LinhaEstoque Linha(ServicoDeReservas servico, string sku) =>
        Assert.Single(servico.Resumo(), l => l.Sku == sku);

    [Fact]
    public void IntegraLoteEncerraAlteraEConciliaTodosOsSkus()
    {
        var servico = Criar();
        Assert.Null(servico.ExecutarLote([
            Reservar("P", ("A", 3), ("B", 2)),
            Reservar("Q", ("A", 2)),
            Alterar("P", ("B", 3)),
            new("confirmar", "Q"),
        ]));
        Assert.Equal(new LinhaEstoque[] { new("A", 3, 0, 2), new("B", 0, 3, 0), new("C", 0, 0, 0) },
            servico.Resumo());
        Assert.Equal(3, servico.Saldo("A"));
    }

    [Fact]
    public void IntegraLoteAlterarUsaProprioSaldoEDevolveOmitidos()
    {
        var servico = Criar();
        Assert.Null(servico.ExecutarLote([
            Reservar("P", ("A", 4), ("B", 3)),
            Alterar("P", ("A", 5)),
            Reservar("Q", ("B", 3)),
        ]));
        Assert.Equal(new LinhaEstoque("A", 0, 5, 0), Linha(servico, "A"));
        Assert.Equal(new LinhaEstoque("B", 0, 3, 0), Linha(servico, "B"));
    }

    [Fact]
    public void IntegraLoteRecusaAlteracaoQueUsariaSaldoDeOutroCodigo()
    {
        var servico = Criar();
        Assert.Null(servico.ExecutarLote([Reservar("P", ("A", 1)), Reservar("Q", ("A", 4))]));
        Assert.Equal(0, servico.ExecutarLote([Alterar("P", ("A", 2))]));
        Assert.Equal(new LinhaEstoque("A", 0, 5, 0), Linha(servico, "A"));
        Assert.True(servico.Cancelar("P"));
        Assert.Equal(new LinhaEstoque("A", 1, 4, 0), Linha(servico, "A"));
    }

    [Fact]
    public void IntegraLoteComFalhaReverteConfirmacaoEReutilizacaoDoCodigo()
    {
        var servico = Criar();
        Assert.True(servico.Reservar("P", Itens(("A", 4))));
        Assert.Equal(2, servico.ExecutarLote([
            new("confirmar", "P"), Reservar("P", ("B", 3)), Reservar("Q", ("A", 2)),
        ]));
        Assert.Equal(new LinhaEstoque("A", 1, 4, 0), Linha(servico, "A"));
        Assert.Equal(new LinhaEstoque("B", 3, 0, 0), Linha(servico, "B"));
        Assert.True(servico.Cancelar("P"));
        Assert.Equal(5, servico.Saldo("A"));
    }

    [Fact]
    public void IntegraLoteReportaPrimeiraFalhaDeNegocioAntesDeErroPosterior()
    {
        var servico = Criar();
        Assert.Equal(1, servico.ExecutarLote([
            Reservar("P", ("A", 1)), Reservar("P", ("B", 1)), new("inválido", "Q"),
        ]));
        Assert.Equal(new LinhaEstoque("A", 5, 0, 0), Linha(servico, "A"));
    }

    [Fact]
    public void IntegraLotePreservaCasosEVariantesUnicodeDeSkuECodigo()
    {
        var servico = new ServicoDeReservas(Itens(("é", 2), ("E\u0301", 8), ("É", 9)));
        Assert.Null(servico.ExecutarLote([Reservar("P", ("é", 2)), Reservar("p", ("É", 3))]));
        Assert.Equal(new LinhaEstoque[] { new("E\u0301", 8, 0, 0), new("É", 6, 3, 0), new("é", 0, 2, 0) },
            servico.Resumo());
        Assert.Equal(0, servico.ExecutarLote([Reservar("Q", ("e\u0301", 1))]));
        Assert.Equal(new LinhaEstoque("é", 0, 2, 0), Linha(servico, "é"));
    }

    [Fact]
    public void IntegraLoteComSeedConfereComOraculoDeQuantidadesEIndicesDeFalha()
    {
        const int capacidade = 600;
        var servico = new ServicoDeReservas(Itens(("X", capacidade)));
        var ativas = new Dictionary<string, int>();
        int confirmado = 0;
        var rng = new Random(601);
        for (int i = 0; i < 420; i++)
        {
            var novas = new Dictionary<string, int>(ativas);
            int novoConfirmado = confirmado;
            var operacoes = new List<OperacaoReserva>();
            int? falha = null;
            int tamanho = rng.Next(1, 5);
            for (int j = 0; j < tamanho; j++)
            {
                string codigo = rng.Next(11).ToString();
                int qtd = rng.Next(1, 10);
                int tipo = rng.Next(4);
                operacoes.Add(tipo switch
                {
                    0 => Reservar(codigo, ("X", qtd)),
                    1 => Alterar(codigo, ("X", qtd)),
                    2 => new("cancelar", codigo),
                    _ => new("confirmar", codigo),
                });
                if (falha.HasValue)
                    continue;

                bool existe = novas.TryGetValue(codigo, out int anterior);
                int livre = capacidade - novoConfirmado - novas.Values.Sum();
                bool valida = tipo switch
                {
                    0 => !existe && qtd <= livre,
                    1 => existe && qtd <= livre + anterior,
                    _ => existe,
                };
                if (!valida)
                    falha = j;
                else if (tipo == 0 || tipo == 1)
                    novas[codigo] = qtd;
                else
                {
                    novas.Remove(codigo);
                    if (tipo == 3)
                        novoConfirmado += anterior;
                }
            }

            Assert.Equal(falha, servico.ExecutarLote(operacoes));
            if (falha is null)
            {
                ativas = novas;
                confirmado = novoConfirmado;
            }
            int reservado = ativas.Values.Sum();
            Assert.Equal(new LinhaEstoque("X", capacidade - confirmado - reservado, reservado, confirmado),
                Assert.Single(servico.Resumo()));
        }
    }

    [Fact]
    public void ContratoEstoqueTrocaFalhaSemMoverNenhumSaldo()
    {
        var estoque = new Estoque(Itens(("A", 5), ("B", 3)));
        Assert.True(estoque.Trocar(Itens(), Itens(("A", 4))));
        Assert.False(estoque.Trocar(Itens(("A", 4)), Itens(("A", 5), ("B", 4))));
        Assert.Equal(1, estoque.Saldo("A"));
        Assert.Equal(3, estoque.Saldo("B"));
        Assert.True(estoque.Trocar(Itens(("A", 4)), Itens(("A", 5))));
        Assert.Equal(0, estoque.Saldo("A"));
    }

    [Fact]
    public void ContratoEstoqueCopiaCapacidadesESaldosIndependentemente()
    {
        var estoque = new Estoque(Itens(("A", 5)));
        Assert.True(estoque.Trocar(Itens(), Itens(("A", 4))));
        var copia = estoque.Copiar();
        Assert.True(copia.Trocar(Itens(("A", 4)), Itens(("A", 1))));
        Assert.Equal(1, estoque.Saldo("A"));
        Assert.Equal(4, copia.Saldo("A"));
        Assert.Equal(5, copia.SaldosIniciais()["A"]);
    }

    [Fact]
    public void ContratoRelatorioDistingueConfirmadoDeReservado()
    {
        var iniciais = Itens(("B", 0), ("A", 8));
        var livres = Itens(("A", 2), ("B", 0));
        var linhas = RelatorioReservas.Gerar(iniciais, sku => livres[sku], [Itens(("A", 1)), Itens(("A", 2))]);
        Assert.Equal(new LinhaEstoque[] { new("A", 2, 3, 3), new("B", 0, 0, 0) }, linhas);
    }
}
