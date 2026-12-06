# Implemente um serviço de reserva de estoque

Implemente `public class ServicoDeReservas` no arquivo `ServicoDeReservas.cs`, no namespace `Solucao`. Use as assinaturas abaixo.

```csharp
public ServicoDeReservas(IReadOnlyDictionary<string, int> estoqueInicial)
public int Saldo(string sku)
public bool Reservar(string codigo, IReadOnlyDictionary<string, int> itens)
public bool Cancelar(string codigo)
```

`estoqueInicial` mapeia SKU para quantidade não negativa. O serviço deve copiar esse estoque. Compare SKUs e códigos exatamente, com distinção de maiúsculas. `Saldo` devolve a quantidade disponível, ou zero para SKU desconhecido.

Uma reserva válida tem um código ainda não reservado e ao menos um item. Todos os SKUs precisam existir e cada quantidade precisa ser positiva e caber no saldo disponível. Se qualquer condição falhar, `Reservar` retorna `false` sem mudar nenhum saldo nem registrar o código. Após sucesso, retorna `true`, desconta todas as quantidades e registra uma cópia dos itens reservados.

`Cancelar` retorna `true` quando encontra uma reserva ativa, devolve suas quantidades e libera seu código para uso futuro. Retorna `false` quando o código não está ativo. Os dicionários de entrada não devem ser alterados pelo serviço ou influenciá-lo depois das chamadas. Considere chamadas sequenciais sem argumentos nulos. Use o projeto .NET existente.
