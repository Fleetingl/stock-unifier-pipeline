import os
import pandas as pd
from layout_schema import get_layout_columns

# Carregar o CSV
input_path = os.environ.get("WAREHOUSE_INPUT_CSV", "sample_warehouse.csv")
df = pd.read_csv(input_path, sep=';')
area_col, zone_col, aisle_col, level_col, position_col, status_col, class_col = get_layout_columns()

# Função para formatar a Rua
def format_rua(travee):
    if pd.isna(travee):
        return ""
    return str(travee).strip().strip('/').lower()

# Função para formatar o Nível com 2 dígitos
def format_nivel(niveau):
    if pd.isna(niveau):
        return "00"
    try:
        return f"{abs(int(niveau)):02d}"
    except (ValueError, TypeError):
        niv_str = str(niveau).strip()
        return niv_str if niv_str else "00"

# Função para formatar a Pilha com 2 dígitos
def format_pile(pile):
    if pd.isna(pile):
        return "00"
    try:
        return f"{abs(int(pile)):02d}"
    except (ValueError, TypeError):
        p_str = str(pile).strip()
        return p_str if p_str else "00"

# 1. Coluna 1: Endereço Completo com Pilha Original
df['ENDERECO_COMPLETO'] = df.apply(
    lambda r: f"{format_rua(r[aisle_col])}-{format_nivel(r[level_col])}-{format_pile(r[position_col])}",
    axis=1
)

# 2. Coluna 2: Endereço com Pilha Recomeçando a cada Mudança de Nível
df['PILHA_RECOMEÇADA'] = df.groupby([zone_col, aisle_col, level_col]).cumcount() + 1
df['ENDERECO_PILHA_RECOMEÇADA'] = df.apply(
    lambda r: f"{format_rua(r[aisle_col])}-{format_nivel(r[level_col])}-{format_pile(r['PILHA_RECOMEÇADA'])}",
    axis=1
)

df = df.drop(columns=['PILHA_RECOMEÇADA'])

# Salvar o resultado
df.to_csv('resultado_processado.csv', sep=';', index=False, encoding='utf-8-sig')
print("Arquivo processado com sucesso!")
