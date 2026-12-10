# Apresentação: pipeline de dados logísticos

## Visão geral

A solução transforma relatórios operacionais descentralizados em uma camada
analítica padronizada para BI. O desenho separa ingestão, limpeza,
consolidação incremental e consumo analítico.

```mermaid
flowchart LR
    A[Relatórios operacionais] --> B[Normalização e validação]
    B --> C[Consolidação incremental]
    C --> D[CSV e Parquet]
    D --> E[Dashboards e análises]
```

## Problemas tratados

| Problema | Tratamento |
| --- | --- |
| Códigos e descrições inconsistentes | Normalização de texto e chaves |
| Um item em várias posições | Agregação de endereços sem duplicar estoque |
| Formatos numéricos incompatíveis | Exportação com separadores configuráveis |
| Histórico crescente | Estado processado e armazenamento incremental |
| Falta de rastreabilidade | Snapshot diário e campos de status |

## Regras analíticas

- cobertura = estoque disponível / consumo médio diário;
- excesso = máximo entre zero e estoque menos a cobertura-alvo;
- giro classificado em faixas configuráveis;
- itens fora de ciclo de vida marcados para análise;
- posições de armazenagem identificadas por uma chave estável.

## Execução

Configure `LOGISTICS_INPUT_DIR` e execute:

```bash
python gerar_base_consolidada.py
```

O diretório de entrada deve conter os relatórios que correspondem aos padrões
esperados pelo script. Os arquivos produzidos ficam em `Reports/`.
