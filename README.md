# Pipeline de consolidação logística

Pipeline Python para transformar relatórios operacionais de estoque e ocupação em
datasets consistentes para análise em ferramentas de BI.

## O que o projeto demonstra

- leitura de planilhas, CSV e TXT de diferentes fontes;
- normalização de códigos, endereços e colunas numéricas;
- consolidação incremental em Parquet e CSV;
- cálculo de cobertura, excesso, giro e status de ciclo de vida;
- geração opcional de dados para visualização 3D de posições de armazenagem.

Os dados de entrada e saída são externos ao repositório. Nenhum dataset
operacional, modelo 3D ou credencial é necessário para entender ou reutilizar o
código.

## Estrutura

```text
.
├── gerar_base_consolidada.py       # Pipeline principal
├── layout_schema.py                # Mapeamento configurável de colunas
├── pipeline_config.py              # Aliases, padrões e limites configuráveis
├── gerar_enderecos.py              # Normalização de endereços
├── convert.py                      # Conversor de arquivo delimitado
├── gerar_layout_armazem_3d.rb     # Gerador opcional para SketchUp
├── docs/                           # Guias de modelagem e visualização
└── .gitignore                      # Dados e artefatos locais ignorados
```

Não há notebooks executáveis distribuídos neste snapshot. Notebooks usados
durante explorações locais devem ser revisados antes do compartilhamento e
não devem conter outputs, dados operacionais, caminhos pessoais ou nomes de
sistemas de origem.

## Requisitos

- Python 3.10+
- `pandas`, `numpy`, `openpyxl` e `pyarrow`
- Ruby e SketchUp apenas para o fluxo 3D opcional

Instalação:

```bash
python -m pip install pandas numpy openpyxl pyarrow
```

## Configuração

Defina diretórios locais antes de executar a pipeline:

```powershell
$env:LOGISTICS_INPUT_DIR = "C:\caminho\para\os\dados"
$env:LOGISTICS_PROJECT_DIR = $env:LOGISTICS_INPUT_DIR
python gerar_base_consolidada.py
```

Variáveis disponíveis:

| Variável | Finalidade |
| --- | --- |
| `LOGISTICS_INPUT_DIR` | Diretório raiz dos relatórios de entrada |
| `LOGISTICS_PROJECT_DIR` | Diretório adicional a ser pesquisado |
| `LOGISTICS_NETWORK_DIR` | Diretório opcional de uma fonte de rede |
| `LOGISTICS_MASTER_FILE` | Nome do arquivo de referência mestre |
| `WAREHOUSE_INPUT_FILE` | Entrada do conversor de registros de armazenagem |
| `WAREHOUSE_OUTPUT_CSV` | Saída CSV do conversor |
| `WAREHOUSE_OUTPUT_XLSX` | Saída Excel do conversor |
| `WAREHOUSE_CSV_PATH` | CSV usado pelo gerador Ruby |
| `WAREHOUSE_LAYOUT_COLUMNS` | Sete colunas da fonte, em ordem, separadas por vírgula |
| `PIPELINE_COLUMN_ALIASES` | JSON com aliases regex por campo lógico |
| `PIPELINE_FILE_PATTERNS` | JSON com padrões de nomes de arquivo por fonte |
| `PIPELINE_DATE_PATTERN` | Regex configurável para extrair a data do nome |
| `PIPELINE_DEFAULT_DATE` | Chave usada quando o nome não contém data |
| `PIPELINE_THRESHOLDS` | JSON obrigatório com limites sintéticos definidos pela aplicação |
| `PIPELINE_STATUS_CODES` | JSON com códigos de ocupação |
| `PIPELINE_EXTERNAL_ORIGIN_TOKENS` | Tokens separados por vírgula para classificar origem externa |

Use nomes de arquivo genéricos como `inventory - 2026-01-15.xlsx`,
`packaging - 2026-01-15.xlsx`, `reference - 2026-01-15.xlsx` e
`consumption - 2026-01-15.xlsx`. Os padrões podem ser adaptados no script para
o formato do sistema de origem.

Para fontes delimitadas com nomes diferentes, defina
`WAREHOUSE_LAYOUT_COLUMNS` com sete nomes genéricos na ordem
`area,zone,aisle,level,position,status,class`. O mesmo mapeamento é usado
pelos conversores e pelo gerador opcional de layout.

Os aliases, padrões de arquivos, códigos de status e limites analíticos são
configuração externa obrigatória. O repositório não fornece limites numéricos
de um cenário operacional. Exemplo sintético:

```powershell
$env:PIPELINE_THRESHOLDS = '{"min_key_length":3,"consumption_epsilon":0.01,"target_coverage_days":41,"max_coverage_days":413,"fast_consumption_threshold":23,"aging_bands":[[11,"Band A"],[37,"Band B"],[83,"Band C"]],"status_occupancy_percentages":{"occupied":87,"impacted":41},"lifecycle_open_values":["","active"],"movement_labels":{"fast":"High-Use","slow":"Low-Use","none":"No-Use"}}'
```

## Execução

```bash
python gerar_base_consolidada.py
python gerar_enderecos.py caminho/para/arquivo.csv
python convert.py
```

Os artefatos são gravados em `Reports/` dentro do diretório de entrada. Essa
pasta, além de CSV, XLSX, Parquet e logs, fica fora do controle de versão.

## Privacidade

Não versionar relatórios reais, identificadores de clientes ou fornecedores,
endereços físicos, caminhos pessoais, modelos 3D corporativos, tokens ou
credenciais. Revise também notebooks e seus outputs antes de compartilhar;
use dados sintéticos ao compartilhar exemplos.
