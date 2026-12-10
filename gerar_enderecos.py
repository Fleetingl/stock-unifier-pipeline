import os
import sys
import glob
import pandas as pd
from layout_schema import get_layout_columns

"""
Script de conversão de endereços logísticos
Adiciona duas colunas ao dataset:
 1. ENDERECO_COMPLETO (Rua-Nivel-Pilha Original)
 2. ENDERECO_PILHA_RECOMEÇADA (Rua-Nivel-Pilha reiniciada em 01 a cada Nivel)
"""

def process_file(input_filepath, output_dir=None):
    if not os.path.exists(input_filepath):
        print(f"Erro: Arquivo '{input_filepath}' nao foi encontrado.")
        return

    if output_dir is None:
        output_dir = os.path.join(os.path.dirname(os.path.abspath(input_filepath)), "logistica_reports")

    os.makedirs(output_dir, exist_ok=True)

    print(f"Lendo arquivo: {input_filepath} ...")

    # Suporte para arquivos CSV, TXT e Excel
    if input_filepath.lower().endswith(('.xlsx', '.xls')):
        df = pd.read_excel(input_filepath)
    else:
        with open(input_filepath, 'r', encoding='utf-8', errors='ignore') as f:
            first_line = f.readline()
        sep = ';' if ';' in first_line else ','
        df = pd.read_csv(input_filepath, sep=sep)

    print(f"Total de linhas carregadas: {len(df)}")

    # Verificar colunas obrigatorias
    area_col, zone_col, aisle_col, level_col, position_col, status_col, class_col = get_layout_columns()
    required_cols = [aisle_col, level_col, position_col]
    for col in required_cols:
        if col not in df.columns:
            raise ValueError(f"Coluna obrigatoria '{col}' nao foi encontrada no arquivo. Colunas disponiveis: {df.columns.tolist()}")

    # Funcoes auxiliares de formatacao
    def format_rua(val):
        return str(val).strip().strip('/').lower()

    def format_nivel(val):
        try:
            return f"{abs(int(val)):02d}"
        except:
            return str(val)

    def format_pilha(val):
        try:
            return f"{int(val):02d}"
        except:
            return str(val)

    # 1. Primeira nova coluna: Endereco Completo (com Pilha Original)
    df['ENDERECO_COMPLETO'] = df.apply(
        lambda r: f"{format_rua(r[aisle_col])}-{format_nivel(r[level_col])}-{format_pilha(r[position_col])}",
        axis=1
    )

    # 2. Segunda nova coluna: Endereco com Pilha Recomecada a cada mudanca de Nivel
    group_cols = [c for c in [zone_col, aisle_col, level_col] if c in df.columns]
    df['PILHA_RECOMEÇADA'] = df.groupby(group_cols).cumcount() + 1
    df['ENDERECO_PILHA_RECOMEÇADA'] = df.apply(
        lambda r: f"{format_rua(r[aisle_col])}-{format_nivel(r[level_col])}-{r['PILHA_RECOMEÇADA']:02d}",
        axis=1
    )
    df = df.drop(columns=['PILHA_RECOMEÇADA'])

    # Nomes dos arquivos de saída
    base_name = os.path.splitext(os.path.basename(input_filepath))[0]
    out_csv_processado = os.path.join(output_dir, f"{base_name}_processado.csv")
    out_csv_main = os.path.join(output_dir, "warehouse_addresses.csv")

    df.to_csv(out_csv_processado, sep=';', index=False, encoding='utf-8-sig')
    df.to_csv(out_csv_main, sep=';', index=False, encoding='utf-8-sig')

    print(f"Conversao concluida com sucesso!")
    print(f"Arquivos salvos em:\n  - {out_csv_processado}\n  - {out_csv_main}")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        target = sys.argv[1]
    else:
        script_dir = os.path.dirname(os.path.abspath(__file__))
        candidates = glob.glob(os.path.join(script_dir, "*warehouse*"))
        if candidates:
            target = candidates[0]
        else:
            target = os.path.join(script_dir, "warehouse_addresses.csv")

    process_file(target)
