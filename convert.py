import os
import csv
from layout_schema import get_layout_columns

input_file = os.environ.get("WAREHOUSE_INPUT_FILE", "sample_warehouse.txt")
output_csv = os.environ.get("WAREHOUSE_OUTPUT_CSV", "sample_warehouse.csv")
output_xlsx = os.environ.get("WAREHOUSE_OUTPUT_XLSX", "sample_warehouse.xlsx")

print(f"Lendo o arquivo: {input_file}")

data = []
headers = list(get_layout_columns())

# Tenta abrir com utf-8, e fallback para latin-1 se necessário
encodings = ['utf-8', 'latin-1', 'cp1252']
opened = False
for encoding in encodings:
    try:
        with open(input_file, 'r', encoding=encoding) as f:
            lines = f.readlines()
            opened = True
            print(f"Arquivo aberto com sucesso usando codificação: {encoding}")
            break
    except UnicodeDecodeError:
        continue

if not opened:
    raise ValueError("Não foi possível decodificar o arquivo com nenhuma das codificações padrão.")

for line in lines:
    stripped = line.strip()
    # Linhas de dados começam e terminam com '*'
    if stripped.startswith('*') and stripped.endswith('*'):
        # Divide por '*'
        parts = [p.strip() for p in stripped.split('*')]
        # Como começa e termina com '*', as partes inicial e final serão vazias
        # Ex: "* 78  * 8FECPB *" -> ['', '78', '8FECPB', '']
        if len(parts) == len(headers) + 2:
            fields = [f.strip() for f in parts[1:-1]]
            if fields[0].lower() in {headers[0].lower(), "header"} or fields[0].startswith('***'):
                continue
            data.append(fields)

print(f"Total de registros encontrados: {len(data)}")

# Escreve o arquivo CSV
try:
    with open(output_csv, 'w', newline='', encoding='utf-8-sig') as f:
        # Delimitador ponto e vírgula (;) é excelente para o Excel no Windows em português reconhecer automaticamente
        writer = csv.writer(f, delimiter=';')
        writer.writerow(headers)
        writer.writerows(data)
    print(f"Arquivo CSV gerado com sucesso em: {output_csv}")
except Exception as e:
    print(f"Erro ao escrever CSV: {e}")

# Tenta escrever o arquivo Excel usando pandas
try:
    import pandas as pd
    df = pd.DataFrame(data, columns=headers)
    df.to_excel(output_xlsx, index=False)
    print(f"Arquivo Excel (.xlsx) gerado com sucesso em: {output_xlsx}")
except ImportError:
    print("\nAviso: pandas/openpyxl não estão instalados ou disponíveis. O arquivo Excel (.xlsx) não foi gerado.")
    print("Mas não se preocupe! Você pode abrir o arquivo CSV diretamente no Excel.")
except Exception as e:
    print(f"Erro ao gerar arquivo Excel: {e}")
