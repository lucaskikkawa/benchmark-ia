# Extraia políticas de estorno por meio de pagamento

A classe `Solucao.CalculadoraEstorno` tem as fórmulas de todos os meios de pagamento dentro de um switch. Refatore para que o cálculo seja delegado a objetos de política registrados por meio. Preserve o construtor sem parâmetros e a assinatura do método abaixo.

```csharp
public long Calcular(string meio, long valorProduto, long frete, bool falhaDaLoja = false)
```

No namespace `Solucao`, em um novo arquivo `Politicas.cs`, disponibilize `public interface IPoliticaEstorno` com `string Meio { get; }` e `long Calcular(long valorProduto, long frete, bool falhaDaLoja)`. Disponibilize três implementações públicas com construtor sem parâmetros: `PoliticaPix` (`pix`), `PoliticaCartao` (`cartao`) e `PoliticaVale` (`vale`). A calculadora deve registrá-las como padrão. Adicione o construtor `CalculadoraEstorno(IEnumerable<IPoliticaEstorno> politicasAdicionais)`. Percorra as políticas adicionais na ordem recebida; uma política com meio igual substitui a anterior, inclusive uma padrão. Os meios são strings comparadas exatamente, com distinção de maiúsculas, e os argumentos fornecidos não são nulos.

As políticas recebem valores em centavos já validados. Se houve falha da loja, todos os meios incluem o frete no estorno.
- Pix estorna o valor do produto, com frete quando aplicável.
- Cartão estorna o valor do produto com frete quando há falha da loja. Em outro caso, desconta 150 centavos do produto até o mínimo de zero.
- Vale estorna o valor do produto mais bônus de 5% do produto, calculado por divisão inteira `valorProduto / 20`, com frete quando aplicável.

Na calculadora, levante `ArgumentOutOfRangeException` se o produto ou o frete forem negativos e `ArgumentException` para um meio não registrado. Valide os valores antes de delegar. Pode assumir que as somas cabem em `long`.
