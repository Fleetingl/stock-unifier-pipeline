# Guia de Medidas e Cálculos para Power BI (Logística e Estoque)

Este documento é um guia de referência para a criação do seu Dashboard de Gestão de Estoque no Power BI. Ele lista as principais medidas (DAX) que podem ser extraídas diretamente das bases `Fato_Estoque_Consolidado` (posição atual) e `Historico_Estoque_Consolidado` (evolução diária), detalhando como calculá-las e como exibi-las.

---

## 0. Tabela Calendário Dinâmica em DAX (`dCalendario`)

Esta tabela calculada em DAX se ajusta **automaticamente** ao intervalo de datas presente na sua base de dados (`Historico_Estoque_Consolidado[Data_Snapshot]`), gerando todos os atributos temporais necessários (Ano, Mês, Trimestre, Dia da Semana, Dia Útil, etc.).

### 📝 Como criar no Power BI:
1. No Power BI Desktop, vá na aba **Modelagem** (Modeling) no menu superior.
2. Clique em **Nova Tabela** (New Table).
3. Cole a fórmula DAX abaixo:

```dax
dCalendario =
VAR DataMinima = MIN(Historico_Estoque_Consolidado[Data_Snapshot])
VAR DataMaxima = MAX(Historico_Estoque_Consolidado[Data_Snapshot])

// Garante a cobertura completa dos anos das datas mínima e máxima
VAR InicioAno = DATE(YEAR(IF(ISBLANK(DataMinima), DATE(2026, 1, 1), DataMinima)), 1, 1)
VAR FimAno    = DATE(YEAR(IF(ISBLANK(DataMaxima), DATE(2026, 12, 31), DataMaxima)), 12, 31)

RETURN
ADDCOLUMNS(
    CALENDAR(InicioAno, FimAno),
    "Ano", YEAR([Date]),
    "Mês Nº", MONTH([Date]),
    "Mês Nome", FORMAT([Date], "mmmm", "pt-BR"),
    "Mês Abreviado", FORMAT([Date], "mmm", "pt-BR"),
    "Ano-Mês Classificação", YEAR([Date]) * 100 + MONTH([Date]),
    "Mês/Ano", FORMAT([Date], "mmm/yyyy", "pt-BR"),
    "Trimestre", "T" & INT((MONTH([Date]) - 1) / 3) + 1,
    "Dia", DAY([Date]),
    "Dia da Semana", FORMAT([Date], "dddd", "pt-BR"),
    "Nº Dia Semana", WEEKDAY([Date], 2), // 1 = Segunda-feira, 7 = Domingo
    "É Dia Útil", IF(WEEKDAY([Date], 2) <= 5, "Sim", "Não")
)
```

### 🔗 Como Relacionar no Modelo:
* **Relacionamento Principal:** Ligue `dCalendario[Date]` $\rightarrow$ `Historico_Estoque_Consolidado[Data_Snapshot]` (Cardinalidade **1 para Muitos / 1:N**, Direção de Filtro Único).
* **Relacionamento Secundário (opcional):** Ligue `dCalendario[Date]` $\rightarrow$ `Fato_Estoque_Consolidado[Lifecycle_Date]` (relacionamento inativo para análises de ciclo de vida).
* **Configuração Recomendada:** Clique com o botão direito na tabela `dCalendario` criada e selecione **Marcar como Tabela de Data** (Mark as Date Table), definindo a coluna `Date` como a chave primária de data.

---

## 1. Visão Financeira (Capital Empregado)

Indicadores voltados para a diretoria e gestão financeira do armazém, focados no valor monetário dos itens.

### 💰 Valor Total em Estoque (R$)
* **O que responde:** Qual é o valor total de todo o material físico guardado hoje no armazém?
* **Colunas utilizadas:** `Valor_Estoque_Total_BRL`
* **Fórmula DAX Sugerida:**
  ```dax
  Total_Valor_Estoque = SUM(Fato_Estoque[Valor_Estoque_Total_BRL])
  ```
* **Visual Ideal:** Cartão (Card) para o total atual; Gráfico de Linha (usando a tabela Histórico) para ver a evolução do capital ao longo dos dias.

### 🔒 Estoque Excedente (acima do limite configurado)
* **O que responde:** Quanto de dinheiro está imobilizado em peças cujo volume excede a necessidade para os próximos 2 meses? (Potencial de redução de inventário).
* **Colunas utilizadas:** `Valor_Estoque_Excedente`
* **Fórmula DAX Sugerida:**
  ```dax
  Valor_Estoque_Excedente = SUM(Fato_Estoque[Valor_Estoque_Excedente])
  ```
* **Visual Ideal:** Cartão (Destacado em vermelho); Gráfico de Cascata (Waterfall) quebrando esse valor por `Tipo_Fluxo` ou `Armazem`.

### 📉 Valor em Itens com Ciclo Encerrado
* **O que responde:** Qual o valor associado a itens cujo ciclo de vida já foi encerrado?
* **Colunas utilizadas:** `Valor_Estoque_Total_BRL`, `Lifecycle_Status`
* **Fórmula DAX Sugerida:**
  ```dax
  Valor_Estoque_Obsoleto =
  CALCULATE(
      [Total_Valor_Estoque],
      Fato_Estoque[Lifecycle_Status] = "Obsolete"
  )
  ```
* **Visual Ideal:** Gráfico de Rosca (Donut Chart) comparando valor ativo e valor obsoleto.

---

## 2. Visão Operacional (Volume e Espaço)

Indicadores voltados para os gestores de chão de fábrica e analistas de abastecimento.

### 📦 Volume Físico Total (Qtd. Peças)
* **O que responde:** Quantas unidades físicas de material temos armazenadas no total?
* **Colunas utilizadas:** `Estoque_Geral`
* **Fórmula DAX Sugerida:**
  ```dax
  Total_Pecas_Estoque = SUM(Fato_Estoque[Estoque_Geral])
  ```
* **Visual Ideal:** Cartão (Card); Gráfico de Barras agrupado por `Sub_Armazem_CPPR`.

### 🔢 Total de SKUs Ativos no Armazém
* **O que responde:** Quantas referências (códigos únicos) diferentes estamos gerenciando no momento? (Mede a complexidade da operação).
* **Colunas utilizadas:** `SKU`, `Estoque_Geral`
* **Fórmula DAX Sugerida:**
  ```dax
  Qtd_SKUs_Com_Estoque =
  CALCULATE(
      DISTINCTCOUNT(Fato_Estoque[SKU]),
      Fato_Estoque[Estoque_Geral] > 0
  )
  ```
* **Visual Ideal:** Cartão (Card).

---

## 3. Visão de Saúde do Estoque (Giro e Cobertura)

Indicadores cruciais para evitar rupturas (falta de peça) ou excessos (superlotação).

### ⏳ Dias de Cobertura Global (Média Ponderada)
* **O que responde:** Se parássemos de receber peças hoje, em média, em quantos dias nosso armazém ficaria vazio (baseado no ritmo do Consumo Médio Diário)?
* **Colunas utilizadas:** `Estoque_Geral`, `Daily_Usage`
* **Fórmula DAX Sugerida:**
  *(Nota: Não se deve fazer a média simples da coluna Dias_Cobertura, pois distorce o peso das peças. A forma correta é dividir o estoque total pelo consumo total).*
  ```dax
  Cobertura_Global_Dias =
  DIVIDE(
      SUM(Fato_Estoque[Estoque_Geral]),
      SUM(Fato_Estoque[Daily_Usage]),
      0
  )
  ```
* **Visual Ideal:** Velocímetro (Gauge) com alvo definido na configuração da pipeline.

### 🚦 Distribuição FSN (Fast, Slow, Non-Moving)
* **O que responde:** Qual é o perfil do nosso estoque? Temos muitas peças paradas ocupando espaço?
* **Colunas utilizadas:** `Movement_Class`, `Estoque_Geral` ou `SKU`
* **Fórmulas DAX Sugeridas:**
  ```dax
  % SKUs Non-Moving =
  DIVIDE(
      CALCULATE(DISTINCTCOUNT(Fato_Estoque[SKU]), Fato_Estoque[Movement_Class] = "No-Use"),
      DISTINCTCOUNT(Fato_Estoque[SKU])
  )
  ```
* **Visual Ideal:** Gráfico de Colunas Empilhadas 100% (100% Stacked Column Chart) mostrando a proporção de Fast / Slow / Non-Moving por `Armazem`.

### 🚨 Risco de Ruptura (SKUs Críticos)
* **O que responde:** Quantas peças (e quais são elas) possuem cobertura para menos de 3 dias, correndo risco imediato de parar a linha de produção?
* **Colunas utilizadas:** `SKU`, `Dias_Cobertura`, `Daily_Usage`
* **Fórmula DAX Sugerida:**
  ```dax
  Qtd_SKUs_Em_Ruptura_Risco =
  CALCULATE(
      DISTINCTCOUNT(Fato_Estoque[SKU]),
      Fato_Estoque[Dias_Cobertura] > 0,
      Fato_Estoque[Dias_Cobertura] <= 3,
      Fato_Estoque[Daily_Usage] > 0
  )
  ```
* **Visual Ideal:** Tabela detalhada (Matriz) listando o `SKU`, `Descricao`, `Endereco_Completo` e os `Dias_Cobertura` classificada em ordem crescente.

---

## 4. Estrutura Sugerida das Telas (Abas) do Dashboard

Para organizar essas informações de forma lógica no Power BI, sugerimos a seguinte estrutura de abas:

1. **Visão Executiva (Home):**
   * Cartões com Totais (Valor Total R$, Total de SKUs, Cobertura Global).
   * Gráfico de linha mostrando a evolução do Capital Total (usando a base histórica).
   * Gráfico de Rosca com Valor Ativo vs Valor Obsoleto.

2. **Gestão de Espaço e Capital Travado:**
   * Foco no `Qtd_Estoque_Excedente` e `Valor_Estoque_Excedente`.
   * Matriz detalhando as top 20 peças que mais seguram dinheiro à toa no armazém (Curva A do excesso).

3. **Mapa do Chão de Fábrica (Operacional):**
   * Filtros por área de armazenagem, zona e setor de distribuição.
   * Tabela listando peças, suas quantidades e seus `Endereco_Completo`. Ideal para a equipe que vai realizar movimentações ou buscar as peças Non-Moving para descarte.

4. **Alerta de Ruptura e FSN:**
   * Gráficos da curva FSN.
   * Tabela de alerta (itens com alto uso `Daily_Usage` e baixo `Estoque_Geral`).

> [!TIP]
> **Dica de Modelagem no Power BI:**
> Como a sua base `Historico_Estoque_Consolidado.csv` já possui a coluna `Data_Snapshot`, certifique-se de criar uma **Tabela Calendário (dCalendario)** no Power BI e ligá-la a essa coluna. Isso permitirá que os gráficos de linha funcionem perfeitamente ao longo dos meses e anos.
