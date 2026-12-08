using Solucao;

namespace Testes;

public class LoteTestes
{
    private static Dictionary<string,string> Aliases(params (string Chave,string Destino)[] linhas) =>
        linhas.ToDictionary(linha=>linha.Chave,linha=>linha.Destino);
    private sealed class Politica(string meio,long valor) : IPoliticaEstorno
    {
        public string Meio => meio;
        public long Calcular(long produto,long frete,bool falha) => valor;
    }


    [Fact]
    public void VerbaPorMeioUsaChaveExataEDebitaSomenteOPago()
    {
        var limites = new Dictionary<string,long>();
        limites["x"] = 4;
        limites["X"] = 6;
        limites["z"] = 10;
        var r = LoteEstornos.DistribuirComLimites([
            new("a","x",9,null), new("b","x",99,"politica"),
            new("c","X",4,null), new("d","x",1,null), new("e","sem_limite",9,null)
        ], 11, limites);
        Assert.Equal([4L,0,4,0,3],r.Relatorio.Linhas.Select(x=>x.Pago));
        Assert.Equal(0L,r.Relatorio.Saldo);
        Assert.Equal(0L,r.SaldosPorMeio["x"]);
        Assert.Equal(2L,r.SaldosPorMeio["X"]);
        Assert.Equal(10L,r.SaldosPorMeio["z"]);
        Assert.Equal(4L,limites["x"]);
    }

    [Fact]
    public void VerbaPorMeioValidaLimiteNegativoSemLerItens()
    {
        IEnumerable<CalculoPreparado> Inesperado()
        {
            foreach (var id in new[]{"x"})
                yield return new(id,"x",1, id == "x" ? throw new Exception("enumerou") : null);
        }
        Assert.Throws<ArgumentOutOfRangeException>(() => LoteEstornos.DistribuirComLimites(
            Inesperado(),20,new Dictionary<string,long>{{"x",5},{"y",-1}}));
    }

    [Fact]
    public void IntegraAliasesConcorrentesCompartilhamOMenorTetoLocal()
    {
        var calculadora = new CalculadoraEstorno([],Aliases((" A ","b"),("b","pix")));
        var r = calculadora.CalcularLoteComLimites([
            new("a","A",50,0,false,4), new("b","b",10,0,false,null),
            new("c","pix",9,0,false,null), new("d","vale",9,0,false,null)
        ], 20, new Dictionary<string,long>{{" A ",10},{"b",6},{"cartao",4}});
        Assert.Equal([4L,2,0,9],r.Relatorio.Linhas.Select(x=>x.Pago));
        Assert.Equal(5L,r.Relatorio.Saldo);
        Assert.Equal(0L,r.SaldosPorMeio["pix"]);
        Assert.Equal(4L,r.SaldosPorMeio["cartao"]);
    }

    [Fact]
    public void IntegraValidacaoNumericaPrecedeResolucaoEItens()
    {
        var calculadora = new CalculadoraEstorno();
        Assert.Throws<ArgumentOutOfRangeException>(() => calculadora.CalcularLoteComLimites(
            [],20,new Dictionary<string,long>{{"desconhecido",1},{"pix",-1}}));
        Assert.Throws<ArgumentException>(() => calculadora.CalcularLoteComLimites(
            [],20,new Dictionary<string,long>{{"PIX",1}}));
    }

    [Fact]

    public void EtapaPrioridadePreservaIdsRepetidosERestauraPosicoes()
    {
        var lotes = new CalculoPrioritario[] {
            new(new("x","p",6,null),-1),new(new("x","p",7,null),9),new(new("x","q",5,null),9)
        };
        var r = LoteEstornos.DistribuirPrioritario(lotes,10,new Dictionary<string,long>{{"p",6}});
        Assert.Equal([0L,6,4],r.Relatorio.Linhas.Select(x=>x.Pago));
        Assert.Equal(["sem_saldo","parcial","parcial"],r.Relatorio.Linhas.Select(x=>x.Estado));
        Assert.Equal([new ResumoMeio("p",2,6),new("q",1,4)],r.Relatorio.Meios);
    }

    [Fact]
    public void EtapaEmpateUsaOrdemOriginalEErroNaoConsomeVerba()
    {
        var r = LoteEstornos.DistribuirPrioritario([
            new(new("invalido","p",0,"politica"),int.MaxValue),
            new(new("a","p",3,null),int.MinValue),new(new("b","p",2,null),int.MinValue)],
            2,new Dictionary<string,long>{{"p",5}});
        Assert.Equal([0L,2,0],r.Relatorio.Linhas.Select(x=>x.Pago));
        Assert.Equal(3L,r.SaldosPorMeio["p"]);
        Assert.Equal(new ResumoMeio("p",2,2),Assert.Single(r.Relatorio.Meios));
    }

    [Fact]
    public void EtapaVerbaInvalidaPrecedeEnumeracaoDePedidosPrioritarios()
    {
        static IEnumerable<CalculoPrioritario> Dados() =>
            throw new Exception("O enumerável não deve ser lido.");
        IEnumerable<CalculoPrioritario> diferido = new[]{1}.SelectMany(_ => Dados());
        Assert.Throws<ArgumentOutOfRangeException>(()=>LoteEstornos.DistribuirPrioritario(
            diferido,20,new Dictionary<string,long>{{"p",-2}}));
    }

    private sealed class PoliticaComHistorico(List<long> chamadas) : IPoliticaEstorno
    {
        public string Meio => "teste";
        public long Calcular(long valorProduto,long frete,bool falhaDaLoja)
        {
            chamadas.Add(valorProduto);
            return chamadas.Count;
        }
    }

    [Fact]
    public void IntegraDelegaNaOrdemOriginalMasAlocaNaOrdemDaPrioridade()
    {
        var chamadas = new List<long>();
        var calc = new CalculadoraEstorno([new PoliticaComHistorico(chamadas)],Aliases(("t","teste"),("T","t")));
        var r = calc.CalcularLotePrioritario([
            new(new("a","t",30,0,false,null),0),new(new("b","T",10,0,false,null),10),
            new(new("a","t",90,0,false,null),-1)
        ],10,new Dictionary<string,long>{{"t",4},{"T",2}});
        Assert.Equal([30L,10,90],chamadas);
        Assert.Equal([1L,2,3],r.Relatorio.Linhas.Select(x=>x.Elegivel));
        Assert.Equal([0L,2,0],r.Relatorio.Linhas.Select(x=>x.Pago));
        Assert.Equal(0L,r.SaldosPorMeio["teste"]);
    }

    [Fact]
    public void IntegraErrosDePedidoContinuamPorLinhaAposResolverLimites()
    {
        var calc = new CalculadoraEstorno();
        PedidoEstorno[] pedidos = [new("a","ausente",-1,0,false,null),new("b","ausente",1,0,false,null),
                                  new("b","pix",9,0,false,2)];
        var limites = new Dictionary<string,long>{{"pix",3}};
        var normal = calc.CalcularLoteComLimites(pedidos,3,limites);
        var r = calc.CalcularLotePrioritario(pedidos.Select((pedido,i)=>new PedidoPrioritario(pedido,i)),3,limites);
        Assert.Equal(["valor","meio","integral"],normal.Relatorio.Linhas.Select(x=>x.Estado));
        Assert.Equal(["valor","meio","integral"],r.Relatorio.Linhas.Select(x=>x.Estado));
        Assert.Equal(1L,r.SaldosPorMeio["pix"]);
    }

    [Fact]
    public void IntegraLimitePrevalidadoNaoChegaAPoliticaComEfeito()
    {
        var chamadas = new List<long>();
        var calc = new CalculadoraEstorno([new PoliticaComHistorico(chamadas)]);
        Assert.Throws<ArgumentException>(()=>calc.CalcularLotePrioritario(
            [new(new("a","teste",9,0,false,null),10)],2,new Dictionary<string,long>{{"não existe",2}}));
        Assert.Empty(chamadas);
        var final = calc.CalcularLotePrioritario([new(new("a","teste",9,0,false,null),10)],
            0,new Dictionary<string,long>());
        Assert.Equal([9L],chamadas);
        Assert.Equal(0L,Assert.Single(final.Relatorio.Linhas).Pago);
    }

    [Fact]
    public void FormulaCartaoTruncaEaTarifaNaoVazaParaFalha()
    {
        var politica = new PoliticaCartao();
        Assert.Equal(0,politica.Calcular(149,30,false));
        Assert.Equal(179,politica.Calcular(149,30,true));
    }

    [Fact]
    public void FormulaValeRecebeValoresProntos()
    {
        Assert.Equal(59,new PoliticaVale().Calcular(39,19,true));
    }

    [Fact]
    public void RegistraApenasPoliticasExplicitamenteRecebidas()
    {
        var registro = new RegistroPoliticas([],Aliases(("a","pix")));
        Assert.Throws<ArgumentException>(()=>registro.Resolver("a"));
    }

    [Fact]
    public void ResolveAliasNormalizadoAntesDeAgrupar()
    {
        var politica = new Politica(" Café ",1);
        var registro = new RegistroPoliticas([politica],Aliases((" atalho "," x "),("x","Café")));
        Assert.Equal(new MeioResolvido("Café",politica),registro.Resolver("atalho"));
    }

    [Fact]
    public void UltimaPoliticaECopiaDeAliasesSaoOrdinais()
    {
        var final = new Politica(" x ",8);
        var aliases = Aliases(("a","X"),(" a ","x"),("x","externo"));
        var registro = new RegistroPoliticas([new Politica("x",2),final],aliases);
        aliases.Clear();
        Assert.Equal(new MeioResolvido("x",final),registro.Resolver("a"));
        Assert.Throws<ArgumentException>(()=>registro.Resolver("X"));
    }

    [Fact]
    public void RegistroRecusaCicloSemPolitica()
    {
        var registro = new RegistroPoliticas([],Aliases(("a","b"),("b"," a ")));
        Assert.Throws<ArgumentException>(()=>registro.Resolver("a"));
    }

    [Fact]
    public void EtapaDeSaldoRecebeCalculosProntos()
    {
        var plano = LoteEstornos.Distribuir([new("a","x",4,null),new("b","x",0,"politica"),
            new("c","z",7,null),new("d","A",2,null),new("e","A",0,null)],9);
        Assert.Equal(["integral","politica","parcial","sem_saldo","integral"],plano.Linhas.Select(x=>x.Estado));
        Assert.Equal([4L,0,5,0,0],plano.Linhas.Select(x=>x.Pago));
        Assert.Equal([new ResumoMeio("A",2,0),new("x",1,4),new("z",1,5)],plano.Meios);
        Assert.Equal(0,plano.Saldo);
    }

    [Fact]
    public void LoteValidaSaldoAntesDeEnumerar()
    {
        IEnumerable<CalculoPreparado> Inesperado()
        {
            foreach (var numero in new[]{1})
                yield return (numero == 1 ? throw new Exception("enumerou") : new(numero.ToString(),null,0,null));
        }

        Assert.Throws<ArgumentOutOfRangeException>(()=>LoteEstornos.Distribuir(Inesperado(),-1));
    }

    [Fact]
    public void LoteComFalhaNaoIncluiMeioNoResumo()
    {
        var relatorio = LoteEstornos.Distribuir([new("b","z",100,"politica"),new("a",null,0,"meio")],15);
        Assert.Empty(relatorio.Meios);
        Assert.Equal(15,relatorio.Saldo);
        Assert.Equal([0L,0],relatorio.Linhas.Select(x=>x.Elegivel));
    }

    [Fact]
    public void IntegraTetoIndividualAliasESaldoCompartilhado()
    {
        var calc = new CalculadoraEstorno([],Aliases(("alternativo","pix"),("cadeia","alternativo")));
        var plano = calc.CalcularLote([new("a","cadeia",70,10,true,45),
            new("b","pix",70,10,false,null),new("c","alternativo",2,0,false,null)],60);
        Assert.Equal([45L,15,0],plano.Linhas.Select(linha=>linha.Pago));
        Assert.Equal([new ResumoMeio("pix",3,60)],plano.Meios);
        Assert.Equal(0,plano.Saldo);
    }

    [Fact]
    public void IntegraOrdemDosErrosETetoZero()
    {
        var calc = new CalculadoraEstorno([new Politica("especial",-1)]);
        var plano = calc.CalcularLote([new("a","ausente",-1,0,false,null),new("b","ausente",1,0,false,null),
            new("c","especial",1,0,false,0),new("d","pix",1,0,false,0)],70);
        Assert.Equal(["valor","meio","politica","integral"],plano.Linhas.Select(linha=>linha.Estado));
        Assert.Equal("especial",plano.Linhas[2].Meio);
        Assert.Equal(70,plano.Saldo);
    }
}
