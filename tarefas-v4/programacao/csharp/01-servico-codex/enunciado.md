# Implemente reservas de estoque com lote atômico e relatório

Use o projeto .NET fornecido e o namespace `Solucao`. Entregue os quatro arquivos abaixo. As chamadas são sequenciais. SKUs e códigos são strings não nulas, comparadas com `StringComparer.Ordinal`. O estoque inicial mapeia SKUs para inteiros não negativos.

**`Estoque.cs`** implementa este contrato.

```csharp
public class Estoque
{
    public Estoque(IReadOnlyDictionary<string, int> inicial);
    public int Saldo(string sku);
    public IReadOnlyDictionary<string, int> SaldosIniciais();
    public Estoque Copiar();
    public bool Trocar(IReadOnlyDictionary<string, int> liberar,
                       IReadOnlyDictionary<string, int> reter);
}
```

**`RelatorioReservas.cs`** define os tipos e a agregação usada pelo serviço.

```csharp
public record LinhaEstoque(string Sku, int Livre, int Reservado, int Confirmado);
public record OperacaoReserva(string Tipo, string Codigo, IReadOnlyDictionary<string, int>? Itens = null);

public static class RelatorioReservas
{
    public static IReadOnlyList<LinhaEstoque> Gerar(
        Estoque estoque, IEnumerable<IReadOnlyDictionary<string, int>> ativas);
}
```

**`ServicoDeReservas.cs`** orquestra o estoque, as reservas ativas e o relatório.

```csharp
public class ServicoDeReservas
{
    public ServicoDeReservas(IReadOnlyDictionary<string, int> estoqueInicial);
    public int Saldo(string sku);
    public bool Reservar(string codigo, IReadOnlyDictionary<string, int> itens);
    public bool Alterar(string codigo, IReadOnlyDictionary<string, int> itens);
    public bool Cancelar(string codigo);
    public bool Confirmar(string codigo);
    public int? ExecutarLote(IReadOnlyList<OperacaoReserva> operacoes);
    public IReadOnlyList<LinhaEstoque> Resumo();
}
```

1. `Estoque` copia a entrada. `Saldo` retorna zero para SKU desconhecido. `SaldosIniciais` devolve um retrato independente da capacidade inicial e `Copiar` duplica capacidades e saldos atuais com estado independente.
2. `Trocar` devolve as quantidades de `liberar` e retém as de `reter` em uma operação atômica. Ambos os mapas podem estar vazios. `liberar` contém exclusivamente retenções válidas ainda não devolvidas. Valide cada retenção nova: SKU cadastrado, quantidade positiva e disponibilidade contando a devolução. Falha devolve `false` sem mudar saldos.
3. `Reservar` exige código inativo e mapa não vazio. `Alterar` exige código ativo e mapa não vazio, substituindo a reserva inteira. Só a reserva do próprio código pode contribuir para a devolução. Guarde cópias dos itens aceitos. Falha devolve `false` sem mudar saldos ou códigos.
4. `Cancelar` encerra uma reserva ativa e devolve seus itens. `Confirmar` encerra sem devolver. Ambos retornam `false` se inativa. Em sucesso retornam `true` e liberam o código para uma nova reserva.
5. `ExecutarLote` processa operações na ordem recebida, usando o estado provisório das anteriores. Aceite somente os tipos literais `reservar`, `alterar`, `cancelar` e `confirmar`. Os dois primeiros exigem `Itens` não nulo e os demais exigem `Itens` nulo. Uma operação inválida ou que retornaria `false` aborta o lote. Retorne seu índice a partir de zero e reverta todo o lote, inclusive reservas, confirmações e liberação de códigos. Em sucesso retorne `null`, inclusive para lote vazio.
6. `Resumo` usa `RelatorioReservas.Gerar`, que recebe as reservas ativas daquele estoque. Inclua todos os SKUs cadastrados, inclusive zerados, em ordem ordinal. Por SKU, `Livre` é o saldo, `Reservado` soma apenas reservas ativas e `Confirmado` é a capacidade inicial menos os outros dois. A sobrecarga `Gerar(IReadOnlyDictionary<string,int> iniciais, Func<string,int> saldo, IEnumerable<IReadOnlyDictionary<string,int>> ativas)` recebe capacidades, leitor de saldo e reservas prontos. Retratos anteriores não mudam com novas operações. Nenhuma operação modifica os dicionários do chamador.

## Lote validado e auditoria (`LoteReservas.cs`)

7. `LoteReservas` (classe estática) expõe `ValidaForma(OperacaoReserva)` conforme os tipos e a presença de `Itens` da regra 5 (mapa vazio ainda tem forma válida). `PrimeiraFalha(IReadOnlyList<OperacaoReserva>, Func<OperacaoReserva,bool> executar)` valida cada forma imediatamente antes da chamada, devolve o primeiro índice inválido ou cujo callback retorna falso e para ali (`null` se nenhum). Operação de forma inválida não é encaminhada. O chamador fornece estado provisório.
8. Defina os registros públicos abaixo em `LoteReservas.cs`. `RelatorioReservas.Comparar(IReadOnlyList<LinhaEstoque> antes, IReadOnlyList<LinhaEstoque> depois)` recebe dois retratos prontos dos mesmos SKUs únicos, em qualquer ordem. Retorne somente diferenças não nulas, calculadas como depois menos antes, em ordem ordinal de SKU.

```csharp
public record DiferencaEstoque(string Sku, int Livre, int Reservado, int Confirmado);
public record PassoReserva(int Indice, string Tipo, string Codigo, IReadOnlyList<DiferencaEstoque> Diferencas);
public record AuditoriaReserva(int? Falha, IReadOnlyList<LinhaEstoque> Antes, IReadOnlyList<LinhaEstoque> Depois,
    IReadOnlyList<DiferencaEstoque> Diferencas, IReadOnlyList<PassoReserva> Passos);
```

9. `ServicoDeReservas.ExecutarLoteAuditado(IReadOnlyList<OperacaoReserva> operacoes, bool simular = false)` tem as regras de lote existentes. Em sucesso, `Falha` é `null`, `Depois` é o resultado projetado, `Diferencas` compara `Antes` e `Depois` e `Passos` traz uma entrada por operação na ordem, com diferenças relativas ao estado imediatamente anterior. Em falha, devolva o índice, `Antes` e `Depois` iguais, `Diferencas` e `Passos` vazios. `simular` não grava; sucesso sem simulação confirma o estado projetado. Retratos e passos anteriores são independentes das próximas chamadas.


## Reenvio de lotes

10. `LoteReservas.Equivalentes(anteriores,novas)` recebe duas listas prontas de `OperacaoReserva`. Compare ordem, Tipo e Codigo literais e mapas de Itens por SKU ordinal e quantidade, independentemente da ordem das chaves. Mapa vazio difere de null.
11. `ServicoDeReservas.ExecutarLoteComChave(string chave,IReadOnlyList<OperacaoReserva> operacoes)` aplica o lote auditado. Chave é literal e não vazia (erro `ArgumentException`). Só sucesso registra a chave, guardando cópia da entrada e a auditoria daquele momento. Reenvio equivalente retorna a auditoria original sem reexecutar, mesmo após operações posteriores. Payload divergente para a mesma chave lança `InvalidOperationException` sem alterar estado. Chaves são privadas a cada instância.


12. **Revisão otimista.** `ServicoDeReservas.Revisao` é long, começa em zero e aumenta uma vez por operação bem-sucedida, inclusive no lote confirmado. Simulação, rollback, falha direta e replay não aumentam a revisão. Lote vazio também deixa a revisão intacta.
13. `ExecutarLoteComChave` aceita terceiro argumento `long? revisaoEsperada=null`. `LoteReservas.ValidarReenvio(anteriores,novas,esperada,atual)` recebe duas listas de OperacaoReserva (a anterior é null se a chave é nova), long? e long. Revisão esperada negativa lança ArgumentOutOfRangeException. Chave já registrada resolve equivalência primeiro: payload igual devolve true/reproduz o recibo mesmo com revisão antiga; divergente lança InvalidOperationException. Em chave nova, revisão não nula distinta da atual lança `RevisaoDivergenteException : InvalidOperationException` antes de tentar operar. Do contrário, devolve false e o serviço aplica normalmente.
