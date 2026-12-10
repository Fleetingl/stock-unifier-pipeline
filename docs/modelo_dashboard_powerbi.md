# Modelo de dashboard de estoque

Este blueprint organiza uma página de BI para acompanhamento de estoque,
ocupação, cobertura e ciclo de vida. Os números abaixo são apenas exemplos de
layout; use medidas calculadas sobre os seus próprios dados.

```mermaid
graph TD
    A[Filtros de período e operação] --> B[KPIs]
    B --> C[Evolução temporal]
    B --> D[Distribuição por origem e giro]
    C --> E[Detalhamento de itens e posições]
    D --> E
```

## KPIs sugeridos

- valor total em estoque;
- valor acima da cobertura-alvo;
- quantidade de itens ativos;
- percentual de ocupação;
- quantidade de posições disponíveis.

## Visuais sugeridos

1. Linha temporal para valor e quantidade.
2. Barras por faixa de cobertura.
3. Rosca por origem ou classificação de giro.
4. Tabela com item, descrição, posição, consumo, cobertura e status.

## Cuidados de modelagem

- crie uma tabela calendário baseada no intervalo real de snapshots;
- relacione a dimensão de calendário à data do snapshot;
- use medidas ponderadas para cobertura global;
- não publique dados reais, caminhos locais ou exemplos identificáveis.
