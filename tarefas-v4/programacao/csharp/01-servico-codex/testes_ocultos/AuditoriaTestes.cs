using Solucao;

namespace Testes;

public class AuditoriaTestes
{
    private static Dictionary<string,int> Itens(params (string Sku, int Valor)[] linhas) =>
        linhas.ToDictionary(x=>x.Sku,x=>x.Valor);

    private static ServicoDeReservas Servico() => new(Itens(("B",4),("A",10),("C",0)));

    [Fact]
    public void EquivalenciaDeMapasIgnoraOrdemMasNaoCaixaOuNulidade()
    {
        Assert.True(LoteReservas.Equivalentes([new("reservar","x",Itens(("A",2),("B",1)))],
            [new("reservar","x",Itens(("B",1),("A",2)))]));
        Assert.False(LoteReservas.Equivalentes([new("reservar","x",Itens(("A",2)))],
            [new("reservar","x",Itens(("a",2)))]));
        Assert.False(LoteReservas.Equivalentes([new("cancelar","x")],
            [new("cancelar","x",Itens())]));
    }

    [Fact]
    public void EquivalenciaNaoReordenaOperacoesOuNormalizaCodigo()
    {
        Assert.False(LoteReservas.Equivalentes([new("cancelar","a"),new("confirmar","b")],
            [new("confirmar","b"),new("cancelar","a")]));
        Assert.False(LoteReservas.Equivalentes([new("cancelar","a")], [new("cancelar","A")]));
        Assert.False(LoteReservas.Equivalentes([], [new("cancelar","a")]));
        Assert.True(LoteReservas.Equivalentes([], []));
    }

    [Fact]
    public void IntegraReenvioPreservaEntradaEAuditoriaOriginal()
    {
        var servico = Servico();
        var mapa = Itens(("A",3),("B",2));
        var original = servico.ExecutarLoteComChave("chave",[new("reservar","x",mapa)]);
        mapa["A"] = 6;
        Assert.True(servico.Confirmar("x"));
        Assert.True(servico.Reservar("x",Itens(("A",4))));

        var repetir = servico.ExecutarLoteComChave("chave",[new("reservar","x",Itens(("B",2),("A",3)))]);
        Assert.Null(repetir.Falha);
        Assert.Equal(original.Depois, repetir.Depois);
        Assert.Equal(new LinhaEstoque("A",7,3,0), repetir.Depois[0]);
        Assert.Equal(new LinhaEstoque("A",3,4,3), servico.Resumo()[0]);
        Assert.Throws<InvalidOperationException>(() =>
            servico.ExecutarLoteComChave("chave",[new("reservar","x",mapa)]));
    }

    [Fact]
    public void IntegraChaveSoEConsumidaEmSucessoEIsoladaPorServico()
    {
        var servico = Servico();
        var falha = servico.ExecutarLoteComChave("chave",[new("reservar","x",Itens(("A",11)))]);
        Assert.Equal(0, falha.Falha);
        Assert.Throws<ArgumentException>(()=>servico.ExecutarLoteComChave("",[]));
        Assert.Null(servico.ExecutarLoteComChave("chave",[new("reservar","x",Itens(("A",2)))]).Falha);
        var outro = Servico();
        Assert.Null(outro.ExecutarLoteComChave("chave",[new("reservar","x",Itens(("A",4)))]).Falha);
        Assert.Equal(8,servico.Saldo("A"));
        Assert.Equal(6,outro.Saldo("A"));
    }


    [Fact]
    public void RevisaoPorEtapaDistingueChaveNovaDeReenvio()
    {
        OperacaoReserva[] antes = [new("reservar","a",Itens(("A",1),("B",3)))];
        OperacaoReserva[] igual = [new("reservar","a",Itens(("B",3),("A",1)))];
        Assert.True(LoteReservas.ValidarReenvio(antes,igual,0,9));
        Assert.False(LoteReservas.ValidarReenvio(null,igual,9,9));
        Assert.False(LoteReservas.ValidarReenvio(null,igual,null,9));
        Assert.Throws<RevisaoDivergenteException>(()=>LoteReservas.ValidarReenvio(null,igual,0,9));
    }

    [Fact]
    public void RevisaoPorEtapaValidaNegativoEConflitoAntesDeVersaoAntiga()
    {
        OperacaoReserva[] antes = [new("confirmar","a")];
        Assert.Throws<ArgumentOutOfRangeException>(()=>LoteReservas.ValidarReenvio(antes,antes,-1,2));
        Assert.Throws<InvalidOperationException>(()=>LoteReservas.ValidarReenvio(antes,[new("cancelar","a")],0,2));
    }

    [Fact]
    public void EquivalenciaIgnoraComparadorDoMapaDoChamador()
    {
        var insensivel = new Dictionary<string,int>(StringComparer.OrdinalIgnoreCase){{"a",2}};
        Assert.False(LoteReservas.Equivalentes([new("reservar","r",Itens(("A",2)))],
            [new("reservar","r",insensivel)]));
    }

    [Fact]
    public void IntegraRevisoesDeLotesConfirmadosEDiretosComReplay()
    {
        var s = Servico();
        Assert.Equal(0L,s.Revisao);
        var lote = new OperacaoReserva[] {new("reservar","x",Itens(("A",2))),new("confirmar","x")};
        var recibo = s.ExecutarLoteComChave("lote",lote,0);
        Assert.Null(recibo.Falha);
        Assert.Equal(2L,s.Revisao);
        Assert.True(s.Reservar("x",Itens(("A",3))));
        Assert.Equal(3L,s.Revisao);
        Assert.Equal(recibo.Depois,s.ExecutarLoteComChave("lote",lote,0).Depois);
        Assert.Throws<RevisaoDivergenteException>(()=>s.ExecutarLoteComChave("novo",lote,2));
        Assert.Equal(3L,s.Revisao);
        Assert.Equal(5,s.Saldo("A"));
    }

    [Fact]
    public void IntegraSimulacaoRollbackELoteVazioNaoAvancamRevisao()
    {
        var s = Servico();
        Assert.True(s.Reservar("x",Itens(("A",3))));
        Assert.Null(s.ExecutarLoteAuditado([new("cancelar","x")],simular:true).Falha);
        Assert.Equal(1,s.ExecutarLoteComChave("tente",[new("cancelar","x"),new("confirmar","x")],1).Falha);
        Assert.False(s.Cancelar("ausente"));
        Assert.Null(s.ExecutarLoteComChave("vazio",[],1).Falha);
        Assert.Equal(1L,s.Revisao);
        Assert.Null(s.ExecutarLoteComChave("tente",[new("cancelar","x")],1).Falha);
        Assert.Equal(2L,s.Revisao);
        Assert.Equal(10,s.Saldo("A"));
    }

    [Fact]
    public void IntegraConflitoDePayloadNaoRevalidaLoteJaRegistrado()
    {
        var s = Servico();
        Assert.Null(s.ExecutarLoteComChave("r",[new("reservar","x",Itens(("A",2)))],0).Falha);
        Assert.True(s.Alterar("x",Itens(("A",4))));
        Assert.Throws<InvalidOperationException>(()=>s.ExecutarLoteComChave("r",
            [new("reservar","x", new Dictionary<string,int>(StringComparer.OrdinalIgnoreCase){{"a",2}})],0));
        Assert.Equal(2L,s.Revisao);
        Assert.Equal(6,s.Saldo("A"));
    }

    [Fact]
    public void FormaPreservaDistincaoLiteralEAceitaMapaVazioPreliminarmente()
    {
        Assert.True(LoteReservas.ValidaForma(new("reservar","a",Itens())));
        Assert.True(LoteReservas.ValidaForma(new("confirmar","a")));
        Assert.False(LoteReservas.ValidaForma(new("RESERVAR","a",Itens())));
        Assert.False(LoteReservas.ValidaForma(new("confirmar","a",Itens())));
        Assert.False(LoteReservas.ValidaForma(new("alterar","a")));
    }

    [Fact]
    public void PrimeiraFalhaInterrompeAoReceberRespostaFalsa()
    {
        var ordem = new List<string>();
        var falha = LoteReservas.PrimeiraFalha([new("reservar","a",Itens()),new("alterar","b",Itens()),
            new("confirmar","c"),new("cancelar","d")], op =>
        {
            ordem.Add(op.Codigo);
            return op.Codigo != "b";
        });
        Assert.Equal(1,falha);
        Assert.Equal(["a","b"],ordem);
    }

    [Fact]
    public void FormaInvalidaNuncaChegaAoCallback()
    {
        Assert.Equal(0,LoteReservas.PrimeiraFalha([new("confirmar","a",Itens())],
            _=>throw new Exception("encaminhou")));
        Assert.Null(LoteReservas.PrimeiraFalha([], _=>throw new Exception("encaminhou")));
    }

    [Fact]
    public void DiferencasCalculadasDeRetratosProntosOrdinais()
    {
        IReadOnlyList<LinhaEstoque> antes = [new("a",4,0,0),new("B",0,3,0),new("Z",5,0,0)];
        IReadOnlyList<LinhaEstoque> depois = [new("Z",5,0,0),new("B",0,1,2),new("a",3,1,0)];
        Assert.Equal([new DiferencaEstoque("B",0,-2,2),new("a",-1,1,0)],
            RelatorioReservas.Comparar(antes,depois));
    }

    [Fact]
    public void DiferencasNaoIncluemSkusZeradosOuSemMudanca()
    {
        Assert.Empty(RelatorioReservas.Comparar([new("0",0,0,0),new("A",1,2,3)],
            [new("A",1,2,3),new("0",0,0,0)]));
    }

    [Fact]
    public void EstoqueAceitaTrocaQueAproveitaDevolucaoSemMudarCapacidade()
    {
        var estoque = new Estoque(Itens(("A",4),("B",1)));
        Assert.True(estoque.Trocar(Itens(),Itens(("A",4))));
        Assert.True(estoque.Trocar(Itens(("A",4)),Itens(("A",2),("B",1))));
        Assert.Equal(2,estoque.Saldo("A"));
        Assert.Equal(0,estoque.Saldo("B"));
        Assert.Equal(4,estoque.SaldosIniciais()["A"]);
    }

    [Fact]
    public void PrimeiraFalhaPermiteTodaASequenciaValida()
    {
        var capturadas = new List<OperacaoReserva>();
        OperacaoReserva[] operacoes = [new("reservar","a",Itens(("A",2))),new("confirmar","a")];
        var falha = LoteReservas.PrimeiraFalha(operacoes, op =>
        {
            capturadas.Add(op);
            return true;
        });
        Assert.Null(falha);
        Assert.Equal(operacoes,capturadas);
    }

    [Fact]
    public void IntegraSimulacaoProjetaConfirmacaoSemPublicar()
    {
        var servico = Servico();
        var operacoes = new OperacaoReserva[] {new("reservar","a",Itens(("A",2))),new("confirmar","a")};
        var auditoria = servico.ExecutarLoteAuditado(operacoes,simular:true);
        Assert.Null(auditoria.Falha);
        Assert.Equal([new DiferencaEstoque("A",-2,0,2)],auditoria.Diferencas);
        Assert.Equal([new DiferencaEstoque("A",-2,2,0)],auditoria.Passos[0].Diferencas);
        Assert.Equal([new DiferencaEstoque("A",0,-2,2)],auditoria.Passos[1].Diferencas);
        Assert.Equal(10,servico.Saldo("A"));
        Assert.Equal(0,auditoria.Passos[0].Indice);
        Assert.Equal("confirmar",auditoria.Passos[1].Tipo);
        Assert.Equal("a",auditoria.Passos[1].Codigo);
    }

    [Fact]
    public void IntegraReverteAuditoriaQuandoOperacaoPosteriorFalha()
    {
        var servico = Servico();
        Assert.True(servico.Reservar("x",Itens(("A",8))));
        var auditoria = servico.ExecutarLoteAuditado([
            new("cancelar","x"),
            new("reservar","y",Itens(("A",11)))]);
        Assert.Equal(1,auditoria.Falha);
        Assert.Equal(auditoria.Antes,auditoria.Depois);
        Assert.Empty(auditoria.Diferencas);
        Assert.Empty(auditoria.Passos);
        Assert.Equal(2,servico.Saldo("A"));
        Assert.True(servico.Confirmar("x"));
    }

    [Fact]
    public void IntegraHistoricoMostraMudancaIntermediariaQueZeraNoFinal()
    {
        var servico = Servico();
        Assert.True(servico.Reservar("x",Itens(("A",1))));
        var auditoria = servico.ExecutarLoteAuditado([new("cancelar","x"),new("reservar","y",Itens(("A",1)))]);
        Assert.Null(auditoria.Falha);
        Assert.Empty(auditoria.Diferencas);
        Assert.All(auditoria.Passos,passo=>Assert.Single(passo.Diferencas));
        Assert.False(servico.Confirmar("x"));
        Assert.True(servico.Confirmar("y"));
        Assert.Equal(new LinhaEstoque("A",9,1,0),auditoria.Depois[0]);
    }
}
