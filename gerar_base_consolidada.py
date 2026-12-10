import os
import re
import datetime
import json
import pandas as pd
import numpy as np
import warnings

import functools
from layout_schema import get_layout_columns
from pipeline_config import get_column_aliases, get_file_patterns, get_status_codes, get_thresholds

warnings.filterwarnings("ignore")

# Garantir que todo print exiba imediatamente no console (sem atraso de buffer)
print = functools.partial(print, flush=True)
print("-> Script iniciado. Carregando dependências e verificando diretórios...")

column_aliases = get_column_aliases()
file_patterns = get_file_patterns()
thresholds = get_thresholds()
status_codes = get_status_codes()

def parse_sq_address(addr_sq):
    if not isinstance(addr_sq, str) or '/' not in addr_sq or '-' not in addr_sq:
        return None, None, None, None, None
    try:
        part_left, part_right = addr_sq.strip().split('/')
        rua = part_left[-1]
        arm = part_left[:3] if len(part_left) >= 4 else ""
        sub = part_left[3:-1] if len(part_left) >= 4 else ""
        coluna, nivel = part_right.split('-')
        col_clean = f"{int(coluna):02d}" if coluna.isdigit() else coluna
        niv_clean = f"{int(nivel):02d}" if nivel.isdigit() else nivel

        sk_under = f"{rua}_{col_clean}_{niv_clean}"
        sk_hifen = f"{rua}-{col_clean}-{niv_clean}"
        sk_ponto = f"{rua}.{col_clean}.{niv_clean}"
        sk_pref  = f"R{rua}_C{col_clean}_N{niv_clean}"
        addr_full_hifen = f"{arm}-{sub}-{rua}-{niv_clean}-{col_clean}" if arm and sub else f"{rua}-{niv_clean}-{col_clean}"
        return sk_under, sk_hifen, sk_ponto, sk_pref, addr_full_hifen
    except Exception:
        return None, None, None, None, None


# Diretório de entrada e subpasta de saída. Configure por variável de ambiente
# para manter os dados fora do repositório.
dir_logistica = os.environ.get(
    "LOGISTICS_INPUT_DIR",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "input"),
)
dir_amostras = os.path.join(dir_logistica, "Amostras")
dir_reports = os.path.join(dir_logistica, "Reports")
dir_project = os.environ.get("LOGISTICS_PROJECT_DIR", dir_logistica)

dir_servidor_rede = os.environ.get("LOGISTICS_NETWORK_DIR", "")
os.makedirs(dir_reports, exist_ok=True)

# Arquivos de Saída e Estado armazenados na pasta "Reports"
file_state = os.path.join(dir_reports, "processed_dates.json")
file_parquet_estoque = os.path.join(dir_reports, "historico_estoque_consolidado.parquet")
file_parquet_alveolos = os.path.join(dir_reports, "historico_ocupacao_alveolos.parquet")

file_out_hist_estoque_csv = os.path.join(dir_reports, "Historico_Estoque_Consolidado.csv")
file_out_hist_alveolos_csv = os.path.join(dir_reports, "Historico_Ocupacao_Alveolos.csv")

file_out_warehouse_layout_csv = os.path.join(dir_reports, "Fato_Ocupacao_Alveolos.csv")
file_out_warehouse_layout_xlsx = os.path.join(dir_reports, "Fato_Ocupacao_Alveolos.xlsx")
file_out_estoque_csv = os.path.join(dir_reports, "Fato_Estoque_Consolidado.csv")
file_out_estoque_xlsx = os.path.join(dir_reports, "Fato_Estoque_Consolidado.xlsx")
file_out_resumo_csv = os.path.join(dir_reports, "Resumo_Executivo_KPIs.csv")
file_out_sqs_csv = os.path.join(dir_reports, "Fato_Enderecamento_SQs.csv")
file_out_sqs_xlsx = os.path.join(dir_reports, "Fato_Enderecamento_SQs.xlsx")
file_out_hist_sqs_csv = os.path.join(dir_reports, "Historico_Enderecamento_SQs.csv")
file_parquet_sqs = os.path.join(dir_reports, "historico_enderecamento_sqs.parquet")

file_out_controle_sq7_csv = os.path.join(dir_reports, "Controle_Alveolos_Cheios_SQ7.csv")
file_out_controle_sq7_xlsx = os.path.join(dir_reports, "Controle_Alveolos_Cheios_SQ7.xlsx")


# Arquivos de Alvéolos para o SketchUp
file_out_alv_livres_csv = os.path.join(dir_reports, "Alveolos_Livres_Disponiveis_Sketchup.csv")
file_out_alv_livres_xlsx = os.path.join(dir_reports, "Alveolos_Livres_Disponiveis_Sketchup.xlsx")
file_out_alv_todos_csv = os.path.join(dir_reports, "Alveolos_Todos_Ocupacao_Sketchup.csv")
file_out_alv_todos_xlsx = os.path.join(dir_reports, "Alveolos_Todos_Ocupacao_Sketchup.xlsx")

print("="*80)
print(f"INICIANDO CONSOLIDAÇÃO LOGÍSTICA (PARQUET + CSV HISTÓRICO) -> SAÍDA: {dir_reports}")
print("="*80)

# Carrega histórico de estados processados por módulo
processed_state = {"estoque": [], "alveolos": []}
if os.path.exists(file_state):
    try:
        with open(file_state, 'r') as f:
            data = json.load(f)
            if isinstance(data, dict):
                processed_state = data
            elif isinstance(data, list):
                processed_state = {"estoque": data, "alveolos": data}
    except Exception: pass

# SAFAGUARDA: Se o parquet de histórico não existir, força o reprocessamento de todas as datas
if not os.path.exists(file_parquet_estoque):
    processed_state["estoque"] = []
if not os.path.exists(file_parquet_alveolos):
    processed_state["alveolos"] = []

def find_col(df, patterns):
    if isinstance(patterns, str): patterns = [patterns]
    for pattern in patterns:
        for col in df.columns:
            if re.search(pattern, str(col), re.IGNORECASE):
                return col
    return None


def find_configured_col(df, logical_name):
    return find_col(df, column_aliases.get(logical_name, []))

def read_excel_safe(fpath):
    try:
        return pd.read_excel(fpath)
    except Exception:
        import shutil, tempfile
        try:
            tmp_dir = tempfile.gettempdir()
            tmp_f = os.path.join(tmp_dir, "tmp_sqs_" + os.path.basename(fpath))
            shutil.copyfile(fpath, tmp_f)
            df_out = pd.read_excel(tmp_f)
            try: os.remove(tmp_f)
            except Exception: pass
            return df_out
        except Exception:
            return None

def clean_sku(val):
    if pd.isna(val): return ""
    val_str = str(val).strip()
    if val_str.endswith('.0'): val_str = val_str[:-2]
    return val_str.upper()

def safe_col_series(df, col_name, default=""):
    if col_name and col_name in df.columns:
        return df[col_name]
    return pd.Series(default, index=df.index)

# -----------------------------------------------------------------------------
# CARREGAMENTO E PROCESSAMENTO DA LISTA MESTRE (Métricas & Veículos)
# -----------------------------------------------------------------------------
mestre_file = os.path.join(
    dir_logistica,
    os.environ.get("LOGISTICS_MASTER_FILE", "master_data.xlsx"),
)
df_mestre_grouped = pd.DataFrame(columns=['SKU'])
mestre_skus_base = set()

if os.path.exists(mestre_file):
    try:
        print(f"-> Carregando referência mestre ({os.path.basename(mestre_file)})...")
        df_raw_mestre = pd.read_excel(mestre_file, header=None)
        header_idx = 0
        for idx, row in df_raw_mestre.iterrows():
            key_patterns = column_aliases.get("key", [])
            if any(any(re.search(pattern, str(x), re.IGNORECASE) for pattern in key_patterns) for x in row.values):
                header_idx = idx
                break
        df_m = pd.read_excel(mestre_file, header=header_idx)
        col_m_sku = find_configured_col(df_m, "key")
        col_m_desc = find_configured_col(df_m, "description")
        col_m_vec = find_configured_col(df_m, "vehicle")

        if col_m_sku:
            df_m['SKU'] = df_m[col_m_sku].apply(clean_sku)
            df_m = df_m[df_m['SKU'].str.len() > thresholds["min_key_length"]]

            agg_mestre = {}
            if col_m_desc: agg_mestre[col_m_desc] = 'first'
            if col_m_vec:
                agg_mestre[col_m_vec] = lambda x: ' | '.join([str(v).strip() for v in x.unique() if str(v).strip() != "" and str(v).lower() != "nan"])

            if agg_mestre:
                df_mestre_grouped = df_m.groupby('SKU').agg(agg_mestre).reset_index()
                if col_m_desc: df_mestre_grouped.rename(columns={col_m_desc: 'Descricao_Mestre'}, inplace=True)
                if col_m_vec: df_mestre_grouped.rename(columns={col_m_vec: 'Veiculos_Mestre'}, inplace=True)
                mestre_skus_base = set(df_mestre_grouped['SKU'])
                print(f"-> Referência mestre carregada ({len(df_mestre_grouped):,} itens únicos)!")
    except Exception as e:
        print(f"-> Aviso: falha ao carregar a referência mestre: {e}")

# Mapeamento global de atributos auxiliares
print("-> Mapeando atributos auxiliares...")
sku_origem_map, sku_fnr_map, sku_pais_map, sku_fluxo_map = {}, {}, {}, {}
search_folders_init = [dir_amostras, dir_logistica, dir_project]
for s_dir in search_folders_init:
    if os.path.exists(s_dir):
        for root, _, files in os.walk(s_dir):
            for f in files:
                if "packaging" in f.lower() and f.endswith(".xlsx"):
                    try:
                        print(f"   -> Lendo planilha de embalagem: {f}...")
                        df_ae_init = pd.read_excel(os.path.join(root, f), sheet_name=0)
                        c_s = find_configured_col(df_ae_init, "key")
                        c_o = find_configured_col(df_ae_init, "origin")
                        c_f = find_configured_col(df_ae_init, "supplier")
                        c_p = find_configured_col(df_ae_init, "country")
                        c_x = find_configured_col(df_ae_init, "flow")
                        if c_s:
                            for _, r_ae in df_ae_init.iterrows():
                                sk = clean_sku(r_ae[c_s])
                                if len(sk) > thresholds["min_key_length"]:
                                    if c_o and pd.notna(r_ae[c_o]) and str(r_ae[c_o]).strip() != "": sku_origem_map[sk] = str(r_ae[c_o]).strip()
                                    if c_f and pd.notna(r_ae[c_f]) and str(r_ae[c_f]).strip() != "": sku_fnr_map[sk] = str(r_ae[c_f]).strip()
                                    if c_p and pd.notna(r_ae[c_p]) and str(r_ae[c_p]).strip() != "": sku_pais_map[sk] = str(r_ae[c_p]).strip()
                                    if c_x and pd.notna(r_ae[c_x]) and str(r_ae[c_x]).strip() != "": sku_fluxo_map[sk] = str(r_ae[c_x]).strip()
                    except Exception: pass
print(f"-> Mapeamento de atributos concluído ({len(sku_origem_map):,} itens mapeados)!")

date_pattern = re.compile(
    os.environ.get("PIPELINE_DATE_PATTERN", r".* - (\d{4}-\d{2}-\d{2})\.(xlsx|txt)$"),
    re.IGNORECASE,
)
default_date = os.environ.get("PIPELINE_DEFAULT_DATE", "unknown")
files_by_date = {}

search_folders = [
    dir_amostras,
    dir_logistica,
    dir_project,
    os.path.join(dir_logistica, "Alvéolos"),
    os.path.join(dir_logistica, "Alveolos"),
    os.path.join(dir_logistica, "Estoque"),
    os.path.join(dir_logistica, "warehouse"),
    os.path.join(dir_logistica, "consumption"),
    os.path.join(dir_logistica, "reference_data")
]
if dir_servidor_rede and os.path.exists(dir_servidor_rede):
    search_folders.append(dir_servidor_rede)

print("-> Buscando relatórios por data nas pastas...")
for folder in search_folders:
    if not os.path.exists(folder): continue
    for root, _, files in os.walk(folder):
        if os.path.abspath(root).startswith(os.path.abspath(dir_reports)): continue
        for f in files:
            full_path = os.path.join(root, f)
            match = date_pattern.match(f)
            d_str = match.group(1) if match else default_date
            if d_str not in files_by_date: files_by_date[d_str] = {}

            if re.search(file_patterns["positions"], f, re.IGNORECASE):
                files_by_date[d_str]["positions"] = full_path
            elif re.search(file_patterns["warehouse_layout"], f, re.IGNORECASE) and match:
                files_by_date[d_str]["warehouse_layout"] = full_path
            elif re.search(file_patterns["inventory"], f, re.IGNORECASE) and match:
                files_by_date[d_str]["inventory"] = full_path
            elif re.search(file_patterns["packaging_weight"], f, re.IGNORECASE) and match:
                files_by_date[d_str]["packaging_weight"] = full_path
            elif re.search(file_patterns["packaging"], f, re.IGNORECASE) and match:
                files_by_date[d_str]["packaging"] = full_path
            elif re.search(file_patterns["reference"], f, re.IGNORECASE) and "weight" not in f.lower() and match:
                files_by_date[d_str]["reference"] = full_path
            elif re.search(file_patterns["consumption"], f, re.IGNORECASE) and match:
                files_by_date[d_str]["consumption"] = full_path
            elif re.search(file_patterns["packaging_weight"], f, re.IGNORECASE) and match:
                files_by_date[d_str]["packaging_weight"] = full_path

all_dates = sorted(list(files_by_date.keys()))
print(f"\n[1/3] Identificadas {len(all_dates)} datas de relatórios disponíveis!")

# -----------------------------------------------------------------------------
# SUB-PIPELINE 1: OCUPAÇÃO DE POSIÇÕES
# -----------------------------------------------------------------------------
layout_columns = get_layout_columns()
area_col, zone_col, aisle_col, level_col, position_col, status_col, class_col = layout_columns

for d_str in all_dates:
    if d_str in processed_state["alveolos"]: continue
    data_dict = files_by_date[d_str]
    if "warehouse_layout" not in data_dict: continue

    file_warehouse_layout = data_dict["warehouse_layout"]
    warehouse_layout_data = []
    for enc in ['utf-8', 'latin-1', 'cp1252']:
        try:
            with open(file_warehouse_layout, 'r', encoding=enc) as f:
                lines = f.readlines()
                break
        except UnicodeDecodeError: continue

    for line in lines:
        stripped = line.strip()
        if stripped.startswith('*') and stripped.endswith('*'):
            parts = [p.strip() for p in stripped.split('*')]
            if len(parts) == 9:
                fields = [f.strip() for f in parts[1:-1]]
                if fields[0].lower() not in {area_col.lower(), "header"} and not fields[0].startswith('***'):
                    warehouse_layout_data.append(fields)

    df_warehouse_layout = pd.DataFrame(warehouse_layout_data, columns=layout_columns)
    df_warehouse_layout['Data_Snapshot'] = d_str

    # Limpeza e Formatação de Endereço para o SketchUp
    rua_clean = df_warehouse_layout[aisle_col].apply(lambda s: str(s).strip()[:-1] if str(s).strip().endswith('/') else str(s).strip())
    col_clean = df_warehouse_layout[position_col].apply(lambda s: f"{int(s):02d}" if str(s).strip().isdigit() else str(s).strip())
    niv_clean = df_warehouse_layout[level_col].apply(lambda s: f"{int(str(s).strip()[1:] if str(s).strip().startswith('-') else str(s).strip()):02d}" if str(s).strip().replace('-','').isdigit() else str(s).strip())

    df_warehouse_layout['Rua_Clean'] = rua_clean
    df_warehouse_layout['Coluna_Clean'] = col_clean
    df_warehouse_layout['Nivel_Clean'] = niv_clean

    df_warehouse_layout['Sketchup_RuaColunaNivel_Under'] = rua_clean + "_" + col_clean + "_" + niv_clean
    df_warehouse_layout['Sketchup_RuaColunaNivel_Hifen'] = rua_clean + "-" + col_clean + "-" + niv_clean
    df_warehouse_layout['Sketchup_RuaColunaNivel_Ponto'] = rua_clean + "." + col_clean + "." + niv_clean
    df_warehouse_layout['Sketchup_Prefixado'] = "R" + rua_clean + "_C" + col_clean + "_N" + niv_clean
    def make_her_full_hifen(r):
        listo = str(r.get(zone_col, '')).strip()
        if len(listo) >= 6:
            arm = listo[:3]
            sub = listo[3:]
        else:
            arm = str(r.get(area_col, '')).strip()
            sub = listo
        rua = str(r.get('Rua_Clean', '')).strip()
        col = str(r.get('Coluna_Clean', '')).strip()
        niv = str(r.get('Nivel_Clean', '')).strip()
        col_clean = f"{int(col):02d}" if str(col).isdigit() else str(col)
        niv_clean = f"{int(niv):02d}" if str(niv).isdigit() else str(niv)
        return f"{arm}-{sub}-{rua}-{niv_clean}-{col_clean}"

    df_warehouse_layout['Endereco_Completo_Hifen'] = df_warehouse_layout.apply(make_her_full_hifen, axis=1)

    df_warehouse_layout['Endereco_Completo_Original'] = (
        df_warehouse_layout[area_col].astype(str) + " - area - " +
        df_warehouse_layout[zone_col].astype(str) + " - zona - " +
        df_warehouse_layout[aisle_col].astype(str) + " - corredor - " +
        df_warehouse_layout[position_col].astype(str) + " - posicao - " +
        df_warehouse_layout[level_col].astype(str) + " - nivel"
    )

    etat_map = {
        status_codes['occupied']: 'Occupied',
        status_codes['available']: 'Available',
        status_codes['impacted']: 'Impacted',
        status_codes['anomaly']: 'Anomaly',
    }
    df_warehouse_layout['Status_Ocupacao'] = df_warehouse_layout[status_col].map(lambda x: etat_map.get(str(x).strip(), f'Outro ({x})'))
    occupancy_percentages = thresholds["status_occupancy_percentages"]
    df_warehouse_layout['Percentual_Ocupacao'] = df_warehouse_layout[status_col].apply(
        lambda value: float(occupancy_percentages["occupied"])
        if str(value).strip() == status_codes['occupied']
        else (float(occupancy_percentages["impacted"])
              if str(value).strip() == status_codes['impacted'] else 0.0)
    )
    df_warehouse_layout['ID_Alveolo'] = (df_warehouse_layout[area_col].astype(str) + "-" + df_warehouse_layout[zone_col].astype(str) + "-" +
                               df_warehouse_layout[aisle_col].astype(str) + "-" + df_warehouse_layout[level_col].astype(str) + "-" + df_warehouse_layout[position_col].astype(str))
    df_warehouse_layout['Eixo_X_Pile'] = pd.to_numeric(df_warehouse_layout[position_col], errors='coerce').fillna(0).astype(int)
    travee_uniques = sorted(df_warehouse_layout[aisle_col].unique())
    travee_to_y = {t: idx + 1 for idx, t in enumerate(travee_uniques)}
    df_warehouse_layout['Eixo_Y_Travee'] = df_warehouse_layout[aisle_col].map(travee_to_y)
    df_warehouse_layout['Eixo_Z_Niveau'] = df_warehouse_layout[level_col].apply(lambda n: int(re.sub(r'[^\d]', '', str(n))) if re.sub(r'[^\d]', '', str(n)).isdigit() else 0)

    if os.path.exists(file_parquet_alveolos):
        df_hist_alv = pd.read_parquet(file_parquet_alveolos)
        df_hist_alv = pd.concat([df_hist_alv, df_warehouse_layout], ignore_index=True)
    else: df_hist_alv = df_warehouse_layout

    df_hist_alv.to_parquet(file_parquet_alveolos, index=False)
    processed_state["alveolos"].append(d_str)

# -----------------------------------------------------------------------------
# SUB-PIPELINE 2: ESTOQUE E CONSUMO
# -----------------------------------------------------------------------------
for d_str in all_dates:
    if d_str in processed_state["estoque"]: continue
    data_dict = files_by_date[d_str]
    if "inventory" not in data_dict: continue

    print(f"  -> Processando estoque e consumo para a data: {d_str}")

    # Identifica itens ativos da data (referência mestre, embalagem e referências)
    e_skus, c_skus = set(), set()
    df_p, df_c = None, None

    if "packaging" in data_dict:
        df_p = pd.read_excel(data_dict["packaging"], sheet_name=0)
        c_sku_e = find_configured_col(df_p, "key")
        c_cmj_e = find_configured_col(df_p, "consumption")
        if c_sku_e:
            df_p['SKU'] = df_p[c_sku_e].apply(clean_sku)
            if c_cmj_e:
                df_p['CMJ_val'] = pd.to_numeric(df_p[c_cmj_e], errors='coerce').fillna(0)
                e_skus = set(df_p[df_p['CMJ_val'] > 0]['SKU'])
            else:
                e_skus = set(df_p['SKU'])

    if "reference" in data_dict:
        df_c = pd.read_excel(data_dict["reference"], sheet_name=0)
        c_sku_c = find_configured_col(df_c, "key")
        if c_sku_c:
            c_skus = set(df_c[c_sku_c].dropna().apply(clean_sku))

    active_skus = (mestre_skus_base | e_skus) - {''}
    active_skus = {s for s in active_skus if len(s) > thresholds["min_key_length"]}

    df_master = pd.DataFrame({
        'Data_Snapshot': d_str,
        'SKU': sorted(list(active_skus))
    })

    if not df_mestre_grouped.empty:
        df_master = df_master.merge(df_mestre_grouped, on='SKU', how='left')

    # Estoque
    df_inventory = pd.read_excel(data_dict["inventory"], sheet_name=0)
    col_sku = find_configured_col(df_inventory, "key")
    col_desc = find_configured_col(df_inventory, "description")
    col_est_geral = find_configured_col(df_inventory, "inventory_total")
    col_est_disp = find_configured_col(df_inventory, "inventory_available")

    if col_sku:
        df_inventory['SKU'] = df_inventory[col_sku].apply(clean_sku)
        df_inventory['Estoque_Geral'] = pd.to_numeric(safe_col_series(df_inventory, col_est_geral, 0), errors='coerce').fillna(0)
        df_inventory['Estoque_Disponivel'] = pd.to_numeric(safe_col_series(df_inventory, col_est_disp, 0), errors='coerce').fillna(0)

        agg_s = {'Estoque_Geral': 'sum', 'Estoque_Disponivel': 'sum'}
        if col_desc: agg_s[col_desc] = 'first'

        df_s_grouped = df_inventory.groupby('SKU').agg(agg_s).reset_index()
        if col_desc: df_s_grouped.rename(columns={col_desc: 'Descricao_Inventario'}, inplace=True)

        df_master = df_master.merge(df_s_grouped, on='SKU', how='left')

    df_master['Estoque_Geral'] = df_master['Estoque_Geral'].fillna(0)
    df_master['Estoque_Disponivel'] = df_master['Estoque_Disponivel'].fillna(0)

    desc_m = safe_col_series(df_master, 'Descricao_Mestre', '')
    desc_s = safe_col_series(df_master, 'Descricao_Inventario', '')
    df_master['Descricao'] = desc_m.fillna(desc_s).fillna('')
    df_master.drop(columns=['Descricao_Mestre', 'Descricao_Inventario'], inplace=True, errors='ignore')

    # Análise Embalagem
    if df_p is not None:
        c_sku = find_configured_col(df_p, "key")
        c_pr = find_configured_col(df_p, "price")
        c_cmj = find_configured_col(df_p, "consumption")
        c_arm = find_configured_col(df_p, "warehouse")
        c_flx = find_configured_col(df_p, "flow")
        c_ori = find_configured_col(df_p, "origin")
        c_fnr = find_configured_col(df_p, "supplier")
        c_pas = find_configured_col(df_p, "country")

        if c_sku:
            df_p['SKU'] = df_p[c_sku].apply(clean_sku)
            df_p_sub = pd.DataFrame({
                'SKU': df_p['SKU'],
                'Prix_Produit': safe_col_series(df_p, c_pr, None),
                'Daily_Usage_Raw': pd.to_numeric(safe_col_series(df_p, c_cmj, 0), errors='coerce').fillna(0),
                'Armazem': safe_col_series(df_p, c_arm, ""),
                'Tipo_Fluxo': safe_col_series(df_p, c_flx, ""),
                'Origem': safe_col_series(df_p, c_ori, ""),
                'Fornecedor': safe_col_series(df_p, c_fnr, ""),
                'Pais': safe_col_series(df_p, c_pas, "")
            }).drop_duplicates(subset=['SKU'], keep='first')
            df_master = df_master.merge(df_p_sub, on='SKU', how='left')

    # Referências complementares
    if df_c is not None:
        c_sku = find_configured_col(df_c, "key")
        c_pr = find_configured_col(df_c, "price")
        c_pk = find_configured_col(df_c, "address")
        c_fds = find_configured_col(df_c, "lifecycle_date")
        c_arm = find_configured_col(df_c, "warehouse")
        c_sub = find_configured_col(df_c, "sub_warehouse")
        if c_sku:
            df_c['SKU'] = df_c[c_sku].apply(clean_sku)
            df_c['Endereco_Completo'] = (
                safe_col_series(df_c, c_arm, '').fillna('').astype(str) + " - armazem - " +
                safe_col_series(df_c, c_sub, '').fillna('').astype(str) + " - sub armazem - " +
                safe_col_series(df_c, c_pk, '').fillna('').astype(str) + " - endereco picking"
            ).replace(" - armazem -  - sub armazem -  - endereco picking", "")

            agg_c = {'Endereco_Completo': lambda x: ' | '.join([str(s) for s in x.unique() if str(s).strip() != ""])}
            if c_pr: agg_c[c_pr] = 'first'
            if c_fds: agg_c[c_fds] = 'first'

            df_c_sub = df_c.groupby('SKU').agg(agg_c).reset_index()
            if c_pr: df_c_sub.rename(columns={c_pr: 'Preco_Peca'}, inplace=True)
            if c_fds: df_c_sub.rename(columns={c_fds: 'Lifecycle_Date_Raw'}, inplace=True)
            df_master = df_master.merge(df_c_sub, on='SKU', how='left')

    # consumption_PTO
    if "consumption" in data_dict:
        df_pto = pd.read_excel(data_dict["consumption"], sheet_name=0)
        c_sku = find_configured_col(df_pto, "key")
        c_pto = find_configured_col(df_pto, "point")
        c_str = find_configured_col(df_pto, "sector")
        if c_sku:
            df_pto['SKU'] = df_pto[c_sku].apply(clean_sku)
            df_pto_sub = pd.DataFrame({
                'SKU': df_pto['SKU'],
                'Ponto_Consumo': safe_col_series(df_pto, c_pto, ""),
                'Setor_Distribuição': safe_col_series(df_pto, c_str, "")
            }).drop_duplicates(subset=['SKU'], keep='first')
            df_master = df_master.merge(df_pto_sub, on='SKU', how='left')

    # Preenchimento de atributos via mapeamento global
    for col_target, map_target in [('Origem', sku_origem_map), ('Fornecedor', sku_fnr_map), ('Pais', sku_pais_map), ('Tipo_Fluxo', sku_fluxo_map)]:
        if col_target not in df_master.columns:
            df_master[col_target] = df_master['SKU'].map(map_target).fillna('Outros')
        else:
            df_master[col_target] = df_master[col_target].replace(r'^\s*$', np.nan, regex=True).fillna(df_master['SKU'].map(map_target)).fillna('Outros')

    external_tokens = [str(token).upper() for token in os.environ.get(
        "PIPELINE_EXTERNAL_ORIGIN_TOKENS", "external,imported"
    ).split(",") if token.strip()]
    df_master['Origin_Class'] = np.where(
        df_master['Origem'].str.upper().apply(lambda value: any(token in value for token in external_tokens)),
        "External",
        "Local",
    )

    p_prod = df_master['Prix_Produit'] if 'Prix_Produit' in df_master.columns else pd.Series(np.nan, index=df_master.index)
    p_peca = df_master['Preco_Peca'] if 'Preco_Peca' in df_master.columns else pd.Series(np.nan, index=df_master.index)

    df_master['Preco_Unitario_BRL'] = p_prod.fillna(p_peca).fillna(0.0)
    df_master['Preco_Unitario_BRL'] = pd.to_numeric(df_master['Preco_Unitario_BRL'], errors='coerce').fillna(0.0)
    df_master['Valor_Estoque_Total_BRL'] = df_master['Estoque_Geral'] * df_master['Preco_Unitario_BRL']

    cmj_series = df_master['Daily_Usage_Raw'] if 'Daily_Usage_Raw' in df_master.columns else pd.Series(0.0, index=df_master.index)
    df_master['Daily_Usage'] = pd.to_numeric(cmj_series, errors='coerce').fillna(0.0)
    df_master['Daily_Usage'] = pd.to_numeric(cmj_series, errors='coerce').fillna(0.0).round(2)
    df_master['Daily_Usage'] = np.where(
        df_master['Daily_Usage'] < float(thresholds["consumption_epsilon"]),
        0.0,
        df_master['Daily_Usage'],
    )

    max_coverage_days = float(thresholds["max_coverage_days"])
    target_coverage_days = float(thresholds["target_coverage_days"])
    dias_calc = np.where(
        (df_master['Daily_Usage'] > 0) & (df_master['Estoque_Geral'] > 0),
        df_master['Estoque_Geral'] / df_master['Daily_Usage'],
        max_coverage_days
    )
    dias_calc = np.where(df_master['Estoque_Geral'] <= 0, 0.0, dias_calc)
    df_master['Dias_Cobertura'] = np.clip(dias_calc, 0.0, max_coverage_days).round(2)

    def classificar_aging_consumo(row):
        est = row['Estoque_Geral']
        dias = row['Dias_Cobertura']
        bands = thresholds["aging_bands"]
        if est <= 0:
            return "00. No Stock"
        for index, (limit, label) in enumerate(bands, start=1):
            if dias <= float(limit):
                return label
        return f"{len(bands) + 1:02d}. Above configured range"

    df_master['Faixa_Aging'] = df_master.apply(classificar_aging_consumo, axis=1)

    qtd_excedente = np.where(
        df_master['Daily_Usage'] == 0,
        df_master['Estoque_Geral'],
        np.maximum(0.0, df_master['Estoque_Geral'] - (target_coverage_days * df_master['Daily_Usage']))
    )
    df_master['Qtd_Estoque_Excedente'] = np.round(qtd_excedente, 2)
    df_master['Valor_Estoque_Excedente'] = np.round(df_master['Qtd_Estoque_Excedente'] * df_master['Preco_Unitario_BRL'], 2)
    df_master['Eh_Estoque_Excedente'] = df_master['Qtd_Estoque_Excedente'] > 0

    movement_labels = thresholds["movement_labels"]
    df_master['Movement_Class'] = df_master['Daily_Usage'].apply(
        lambda c: movement_labels["fast"] if c > float(thresholds["fast_consumption_threshold"])
        else (movement_labels["slow"] if c > 0 else movement_labels["none"])
    )

    # Lógica de ciclo de vida
    if 'Lifecycle_Date_Raw' in df_master.columns:
        lifecycle_open_values = {str(value) for value in thresholds["lifecycle_open_values"]}
        df_master['Lifecycle_Status'] = np.where(
            pd.isna(df_master['Lifecycle_Date_Raw']) |
            df_master['Lifecycle_Date_Raw'].astype(str).isin(lifecycle_open_values),
            "Active",
            np.where(
                pd.to_datetime(df_master['Lifecycle_Date_Raw'], errors='coerce') <= pd.to_datetime(df_master['Data_Snapshot'], errors='coerce'),
                "Obsolete",
                "Active"
            )
        )
        df_master['Lifecycle_Date'] = pd.to_datetime(df_master['Lifecycle_Date_Raw'], errors='coerce').dt.strftime('%Y-%m-%d')
        df_master.drop(columns=['Lifecycle_Date_Raw'], inplace=True, errors='ignore')
    else:
        df_master['Lifecycle_Status'] = 'Unknown'
        df_master['Lifecycle_Date'] = ''

    # Incorporação da Planilha Lista SQs (Endereçamento Real das Referências)
    if "positions" in data_dict:
        try:
            df_sq_raw = read_excel_safe(data_dict["positions"])
            if df_sq_raw is not None:
                c_sq_sku  = find_configured_col(df_sq_raw, "key")
                c_sq_addr = find_configured_col(df_sq_raw, "address")
                c_sq_num  = find_configured_col(df_sq_raw, "sequence")
                c_sq_qtd  = find_configured_col(df_sq_raw, "quantity")
                c_sq_ec   = find_configured_col(df_sq_raw, "classification")
                c_sq_cof  = find_configured_col(df_sq_raw, "supplier")
                c_sq_arm  = find_configured_col(df_sq_raw, "warehouse")
                c_sq_sub  = find_configured_col(df_sq_raw, "sub_warehouse")

                if c_sq_sku and c_sq_addr:
                    df_sq_raw['SKU'] = df_sq_raw[c_sq_sku].apply(clean_sku)
                    parsed_sq = df_sq_raw[c_sq_addr].apply(parse_sq_address)
                    df_sq_raw['Sketchup_RuaColunaNivel_Under'] = [p[0] for p in parsed_sq]
                    df_sq_raw['Sketchup_RuaColunaNivel_Hifen'] = [p[1] for p in parsed_sq]
                    df_sq_raw['Sketchup_RuaColunaNivel_Ponto'] = [p[2] for p in parsed_sq]
                    df_sq_raw['Sketchup_Prefixado'] = [p[3] for p in parsed_sq]
                    df_sq_raw['Endereco_Completo_Hifen'] = [p[4] for p in parsed_sq]
                    df_sq_raw['Data_Snapshot'] = d_str

                    df_sq_raw['Endereco_SQ_Original'] = df_sq_raw[c_sq_addr]
                    if c_sq_num: df_sq_raw['SQ_Numero'] = df_sq_raw[c_sq_num]
                    if c_sq_qtd: df_sq_raw['Quantidade'] = pd.to_numeric(df_sq_raw[c_sq_qtd], errors='coerce').fillna(0)
                    if c_sq_ec:  df_sq_raw['Encurso'] = df_sq_raw[c_sq_ec]
                    if c_sq_cof: df_sq_raw['COFOR'] = df_sq_raw[c_sq_cof]
                    if c_sq_arm: df_sq_raw['Armazem_SQ'] = df_sq_raw[c_sq_arm]
                    if c_sq_sub: df_sq_raw['SubArmazem_SQ'] = df_sq_raw[c_sq_sub]

                    sq_rel_cols = [
                        'Data_Snapshot', 'SKU', 'SQ_Numero', 'COFOR', 'Endereco_SQ_Original',
                        'Endereco_Completo_Hifen', 'Armazem_SQ', 'SubArmazem_SQ', 'Encurso', 'Quantidade',
                        'Sketchup_RuaColunaNivel_Under', 'Sketchup_RuaColunaNivel_Hifen',
                        'Sketchup_RuaColunaNivel_Ponto', 'Sketchup_Prefixado'
                    ]
                    sq_rel_present = [c for c in sq_rel_cols if c in df_sq_raw.columns]
                    df_sq_rel = df_sq_raw[sq_rel_present].copy()

                    if os.path.exists(file_parquet_sqs):
                        try:
                            df_h_sqs = pd.read_parquet(file_parquet_sqs)
                            df_h_sqs = pd.concat([df_h_sqs, df_sq_rel], ignore_index=True)
                        except Exception: df_h_sqs = df_sq_rel
                    else: df_h_sqs = df_sq_rel
                    df_h_sqs.to_parquet(file_parquet_sqs, index=False)

                    agg_dict = {
                        'Qtd_Enderecos_Alveolos': ('Sketchup_RuaColunaNivel_Under', lambda x: len(set(x.dropna()))),
                        'Lista_Enderecos_Sketchup': ('Sketchup_RuaColunaNivel_Under', lambda x: " | ".join(sorted(list(set(x.dropna()))))),
                        'Primeiro_Endereco_Sketchup': ('Sketchup_RuaColunaNivel_Under', lambda x: sorted(list(set(x.dropna())))[0] if len(set(x.dropna()))>0 else "")
                    }
                    if c_sq_num: agg_dict['Qtd_SQs'] = (c_sq_num, 'count')
                    if c_sq_qtd: agg_dict['Qtd_Pecas_SQs'] = (c_sq_qtd, 'sum')

                    sq_agg = df_sq_raw.groupby('SKU').agg(**agg_dict).reset_index()
                    df_master = df_master.merge(sq_agg, on='SKU', how='left')
        except Exception as e_sq:
            print(f"    -> Aviso ao processar SQs ({d_str}): {e_sq}")

    for c_sq in ['Qtd_SQs', 'Qtd_Pecas_SQs', 'Qtd_Enderecos_Alveolos']:
        if c_sq in df_master.columns: df_master[c_sq] = df_master[c_sq].fillna(0).astype(int)
    for c_sq in ['Lista_Enderecos_Sketchup', 'Primeiro_Endereco_Sketchup']:
        if c_sq in df_master.columns: df_master[c_sq] = df_master[c_sq].fillna("")

    # Limpeza de colunas auxiliares
    cols_to_drop = [
        c for c in ['Lifecycle_Date_Raw', 'Daily_Usage_Raw', 'Armazem_Reference', 'Sub_Armazem_Reference']
        if c in df_master.columns
    ]
    df_master = df_master.drop(columns=cols_to_drop)

    if os.path.exists(file_parquet_estoque):
        df_hist_est = pd.read_parquet(file_parquet_estoque)
        df_hist_est = pd.concat([df_hist_est, df_master], ignore_index=True)
    else: df_hist_est = df_master

    df_hist_est.to_parquet(file_parquet_estoque, index=False)
    processed_state["estoque"].append(d_str)

# Salva estado modular
with open(file_state, 'w') as f:
    json.dump(processed_state, f, indent=2)

# EXPORTAÇÃO COMPLETA DAS TABELAS HISTÓRICAS E ATUAIS EM CSV E EXCEL
print(f"\n[3/3] Exportando arquivos máster em CSV e Excel para: {dir_reports}")

if os.path.exists(file_parquet_estoque):
    df_all_est = pd.read_parquet(file_parquet_estoque)
    # Exporta Histórico Completo em CSV (compatível com Power BI sem erro de streaming)
    df_all_est.to_csv(file_out_hist_estoque_csv, sep=';', decimal=',', index=False, encoding='utf-8-sig')
    print(f"  -> Arquivo HISTÓRICO COMPLETO CSV de Estoque gerado ({len(df_all_est):,} linhas): {file_out_hist_estoque_csv}")

    # Exporta Última Posição Conhecida
    latest_date_est = df_all_est['Data_Snapshot'].max()
    df_latest_est = df_all_est[df_all_est['Data_Snapshot'] == latest_date_est]
    df_latest_est.to_csv(file_out_estoque_csv, sep=';', decimal=',', index=False, encoding='utf-8-sig')
    df_latest_est.to_excel(file_out_estoque_xlsx, index=False)
    print(f"  -> Fato Estoque Dia Atual gerada ({len(df_latest_est):,} SKUs): {file_out_estoque_csv}")

if os.path.exists(file_parquet_alveolos):
    df_all_alv = pd.read_parquet(file_parquet_alveolos)
    # Exporta Histórico Completo em CSV de Alvéolos
    df_all_alv.to_csv(file_out_hist_alveolos_csv, sep=';', decimal=',', index=False, encoding='utf-8-sig')
    print(f"  -> Arquivo HISTÓRICO COMPLETO CSV de Alvéolos gerado ({len(df_all_alv):,} linhas): {file_out_hist_alveolos_csv}")

    # Exporta Última Posição Conhecida de Alvéolos
    latest_date_alv = df_all_alv['Data_Snapshot'].max()
    df_latest_alv = df_all_alv[df_all_alv['Data_Snapshot'] == latest_date_alv]
    df_latest_alv.to_csv(file_out_warehouse_layout_csv, sep=';', decimal=',', index=False, encoding='utf-8-sig')
    df_latest_alv.to_excel(file_out_warehouse_layout_xlsx, index=False)

    # Exporta Arquivos Específicos para o SketchUp (Alvéolos Livres vs Todos)
    cols_sk = [
        'Sketchup_RuaColunaNivel_Under', 'Sketchup_RuaColunaNivel_Hifen',
        'Sketchup_RuaColunaNivel_Ponto', 'Sketchup_Prefixado',
        'Rua_Clean', 'Coluna_Clean', 'Nivel_Clean',
        area_col, zone_col, aisle_col, position_col, level_col, status_col, 'Status_Ocupacao', class_col, 'Endereco_Completo_Original'
    ]
    cols_export_alv = [c for c in cols_sk if c in df_latest_alv.columns]

    df_livres_alv = df_latest_alv[df_latest_alv[status_col] == status_codes['available']]
    df_livres_alv[cols_export_alv].to_csv(file_out_alv_livres_csv, sep=';', decimal=',', index=False, encoding='utf-8-sig')
    df_livres_alv[cols_export_alv].to_excel(file_out_alv_livres_xlsx, index=False)
    print(f"  -> Alvéolos Livres (Disponíveis) para SketchUp ({len(df_livres_alv):,} vagos): {file_out_alv_livres_csv}")

    df_latest_alv[cols_export_alv].to_csv(file_out_alv_todos_csv, sep=';', decimal=',', index=False, encoding='utf-8-sig')
    df_latest_alv[cols_export_alv].to_excel(file_out_alv_todos_xlsx, index=False)
    print(f"  -> Alvéolos Todos Ocupação para SketchUp ({len(df_latest_alv):,} posições): {file_out_alv_todos_csv}")

if os.path.exists(file_parquet_sqs):
    df_all_sqs = pd.read_parquet(file_parquet_sqs)
    df_all_sqs.to_csv(file_out_hist_sqs_csv, sep=';', decimal=',', index=False, encoding='utf-8-sig')
    print(f"  -> Arquivo HISTÓRICO COMPLETO CSV de Endereçamento SQs gerado ({len(df_all_sqs):,} linhas): {file_out_hist_sqs_csv}")

    latest_date_sqs = df_all_sqs['Data_Snapshot'].max()
    df_latest_sqs = df_all_sqs[df_all_sqs['Data_Snapshot'] == latest_date_sqs]
    df_latest_sqs.to_csv(file_out_sqs_csv, sep=';', decimal=',', index=False, encoding='utf-8-sig')
    df_latest_sqs.to_excel(file_out_sqs_xlsx, index=False)
    print(f"  -> Fato Endereçamento SQs Relacional gerada ({len(df_latest_sqs):,} registros): {file_out_sqs_csv}")

    # Planilha de Controle de Alvéolos Cheios (EN=7) vs Disponíveis
    if os.path.exists(file_parquet_alveolos):
        try:
            df_all_alv = pd.read_parquet(file_parquet_alveolos)
            latest_date_alv = df_all_alv['Data_Snapshot'].max()
            df_latest_alv = df_all_alv[df_all_alv['Data_Snapshot'] == latest_date_alv]

            df_sq7 = df_latest_sqs[df_latest_sqs['Encurso'].astype(str).str.replace('.0','',regex=False) == '7']

            sq7_summary = df_sq7.groupby('Endereco_Completo_Hifen').agg(
                Qtd_SQs_Alocadas=('SQ_Numero', 'count'),
                Qtd_Pecas_Total=('Quantidade', 'sum'),
                Lista_SKUs=('SKU', lambda x: " | ".join(sorted(list(set([str(s) for s in x.dropna() if str(s) != ''])))))
            ).reset_index()

            df_controle_alv = df_latest_alv.merge(sq7_summary, on='Endereco_Completo_Hifen', how='left')
            df_controle_alv['Qtd_SQs_Alocadas'] = df_controle_alv['Qtd_SQs_Alocadas'].fillna(0).astype(int)
            df_controle_alv['Qtd_Pecas_Total'] = df_controle_alv['Qtd_Pecas_Total'].fillna(0)
            df_controle_alv['Lista_SKUs'] = df_controle_alv['Lista_SKUs'].fillna("")
            df_controle_alv['Status_Alveolo_SQ7'] = np.where(
                df_controle_alv['Qtd_SQs_Alocadas'] > 0,
                "Ocupado (SQ EN=7)",
                "Disponível / Livre"
            )

            cols_controle = [
                'Data_Snapshot', 'Endereco_Completo_Hifen', 'Sketchup_RuaColunaNivel_Under',
                zone_col, area_col, 'Rua_Clean', 'Nivel_Clean', 'Coluna_Clean',
                'Status_Alveolo_SQ7', 'Qtd_SQs_Alocadas', 'Qtd_Pecas_Total', 'Lista_SKUs', status_col, class_col
            ]
            cols_controle_present = [c for c in cols_controle if c in df_controle_alv.columns]
            df_controle_export = df_controle_alv[cols_controle_present]

            df_controle_export.to_csv(file_out_controle_sq7_csv, sep=';', decimal=',', index=False, encoding='utf-8-sig')
            df_controle_export.to_excel(file_out_controle_sq7_xlsx, index=False)
            print(f"  -> Planilha de Controle de Alvéolos Cheios (SQ EN=7) gerada ({len(df_controle_export):,} posições): {file_out_controle_sq7_csv}")
        except Exception as e_ctrl:
            print(f"  -> Aviso ao gerar Controle de Alvéolos Cheios: {e_ctrl}")


    # Geração automática do pacote nativo .3DBI para o visual 3Dbi do Power BI
    try:
        import zipfile
        nodes_3d, objects_3d = [], {}
        listos_m, ruas_m, l_idx, r_idx = {}, {}, 0, 0
        bw, bd, bh, vh, aisle, zone_gap = 1.2, 1.0, 1.2, 0.3, 2.5, 5.0

        for i_row, r_alv in df_latest_alv.iterrows():
            ad_u = str(r_alv.get('Sketchup_RuaColunaNivel_Under', ''))
            ad_h = str(r_alv.get('Sketchup_RuaColunaNivel_Hifen', ''))
            ad_p = str(r_alv.get('Sketchup_RuaColunaNivel_Ponto', ''))
            ad_r = str(r_alv.get('Sketchup_Prefixado', ''))
            id_a = str(r_alv.get('ID_Alveolo', ad_u))
            ed_o = str(r_alv.get('Endereco_Completo_Original', id_a))
            ls_c = str(r_alv.get(zone_col, 'zone'))
            ru_c = str(r_alv.get('Rua_Clean', 'Rua'))
            co_c = int(r_alv['Coluna_Clean']) if str(r_alv.get('Coluna_Clean','0')).isdigit() else 0
            ni_c = int(r_alv['Nivel_Num']) if 'Nivel_Num' in r_alv else 0
            et_c = str(r_alv.get(status_col, 'L')).strip()

            if ls_c not in listos_m: listos_m[ls_c] = l_idx; l_idx += 1
            if ru_c not in ruas_m: ruas_m[ru_c] = r_idx; r_idx += 1

            x0 = co_c * (bw + 0.1)
            y0 = (ruas_m[ru_c] * (bd + aisle)) + (listos_m[ls_c] * zone_gap)
            z0 = ni_c * (bh + vh)

            rec_3d = {
                "3dbi_id": ad_u,
                "name": ad_u,
                "Sketchup_RuaColunaNivel_Under": ad_u,
                "Sketchup_RuaColunaNivel_Hifen": ad_h,
                "Sketchup_RuaColunaNivel_Ponto": ad_p,
                "Sketchup_Prefixado": ad_r,
                "ID_Alveolo": id_a,
                "Endereco_Completo_Original": ed_o,
                "subarmazem": ls_c, "rua": ru_c, "coluna": co_c, "nivel": ni_c, "status": et_c
            }
            nodes_3d.append({"name": ad_u, "translation": [x0 + bw/2.0, y0 + bd/2.0, z0 + bh/2.0], "scale": [bw/2.0, bd/2.0, bh/2.0], "extras": rec_3d})
            for k_addr in [ad_u, id_a, ad_h, ad_p, ad_r, ed_o]:
                if k_addr: objects_3d[k_addr] = rec_3d

        gltf_data = json.dumps({"asset": {"generator": "Generic 3D Warehouse Generator", "version": "2.0"}, "scene": 0, "scenes": [{"name": "Warehouse 3D", "nodes": list(range(len(nodes_3d)))}], "nodes": nodes_3d}, indent=2)
        obj_data = json.dumps(objects_3d, indent=2)
        man_data = json.dumps({"version": "1.0", "name": "Warehouse 3D", "total_alveolos": len(df_latest_alv), "model_file": "model.gltf"}, indent=2)

        file_3dbi_target = os.path.join(dir_reports, "warehouse_3d.3dbi")
        with zipfile.ZipFile(file_3dbi_target, 'w', zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("model.gltf", gltf_data)
            zf.writestr("objects.json", obj_data)
            zf.writestr("manifest.json", man_data)
        print(f"  -> Arquivo nativo 3DBI multi-endereço para Power BI gerado com sucesso ({len(df_latest_alv):,} alvéolos 3D): {file_3dbi_target}")
    except Exception as e_3d:
        print(f"  -> Aviso: Falha ao gerar arquivo 3DBI: {e_3d}")

# Cópia automática dos arquivos para a raiz de Logística_reports e do projeto
copy_targets = [dir_logistica, dir_project]
file_3dbi_src = os.path.join(dir_reports, "warehouse_3d.3dbi")
for target_dir in copy_targets:
    for src_f in [file_out_alv_livres_csv, file_out_alv_livres_xlsx, file_out_alv_todos_csv, file_out_alv_todos_xlsx, file_out_estoque_csv, file_out_hist_estoque_csv, file_out_sqs_csv, file_out_sqs_xlsx, file_out_hist_sqs_csv, file_out_controle_sq7_csv, file_out_controle_sq7_xlsx, file_3dbi_src]:
        if os.path.exists(src_f):
            try:
                shutil.copyfile(src_f, os.path.join(target_dir, os.path.basename(src_f)))
            except Exception: pass

copy_script = os.path.join(dir_logistica, "gerar_base_consolidada.py")
try:
    with open(__file__, 'r', encoding='utf-8') as src, open(copy_script, 'w', encoding='utf-8') as dst:
        dst.write(src.read())
except Exception: pass

print("\n" + "="*80)
print("Concluído!")
print("="*80)
