# ==============================================================================
# GERADOR FIEL DE ARMAZÉM 3D COM NÍVEIS VERTICAIS (SKETCHUP & 3DBI)
# ==============================================================================
# Instruções no SketchUp:
# 1. Abra o SketchUp.
# 2. Vá em: Janela -> Console do Ruby (Window -> Ruby Console).
# 3. Cole todo este código e pressione ENTER.
# ==============================================================================

require 'csv'

csv_path = ENV['WAREHOUSE_CSV_PATH'] || File.join(__dir__, 'input', 'Reports', 'Fato_Ocupacao_Alveolos.csv')

unless File.exist?(csv_path)
  puts "Erro: Arquivo CSV não encontrado em \#{csv_path}"
  return
end

model = Sketchup.active_model
model.start_operation("Gerar Armazém 3D Fiel", true)
entities = model.active_entities

materials = model.materials
m_livre = materials.add("Alveolo_Livre")
m_livre.color = Sketchup::Color.new(46, 204, 113) # Verde #2ECC71

m_cheio = materials.add("Alveolo_Cheio")
m_cheio.color = Sketchup::Color.new(52, 152, 219) # Azul #3498DB

m_imp = materials.add("Alveolo_Impactado")
m_imp.color = Sketchup::Color.new(241, 196, 15) # Amarelo #F1C40F

m_ano = materials.add("Alveolo_Anomalia")
m_ano.color = Sketchup::Color.new(231, 76, 60) # Vermelho #E74C3C

bw = 1.2.m   # X: Largura da coluna
bd = 1.0.m   # Y: Profundidade do alvéolo
bh = 1.2.m   # Z: Altura do alvéolo
vh = 0.3.m   # Vão livre entre níveis verticais
aisle = 2.5.m # Rua de circulação
zone_gap = 5.0.m # Separação entre sub-armazéns

listos_map = {}
ruas_map = {}
listo_idx = 0
rua_idx = 0
created_count = 0

puts "Gerando alvéolos 3D com níveis verticais (Z)..."

CSV.foreach(csv_path, headers: true, col_sep: ';') do |row|
  zone_col = ENV['WAREHOUSE_ZONE_COLUMN'] || 'zone'
  aisle_col = ENV['WAREHOUSE_AISLE_COLUMN'] || 'aisle'
  level_col = ENV['WAREHOUSE_LEVEL_COLUMN'] || 'level'
  position_col = ENV['WAREHOUSE_POSITION_COLUMN'] || 'position'
  status_col = ENV['WAREHOUSE_STATUS_COLUMN'] || 'status'
  addr  = row['Sketchup_RuaColunaNivel_Under'] || "\#{row['Rua_Clean']}_\#{row['Coluna_Clean']}_\#{row['Nivel_Clean']}"
  zone  = row[zone_col] || "zone"
  aisle_name = row['Rua_Clean'] || row[aisle_col] || "aisle"
  col   = (row['Coluna_Clean'] || row[position_col] || 0).to_i
  niv   = (row['Nivel_Clean'] || row[level_col] || 0).to_i
  status = (row[status_col] || 'available').to_s.strip

  unless listos_map.key?(zone)
    listos_map[zone] = listo_idx
    listo_idx += 1
  end
  unless ruas_map.key?(aisle_name)
    ruas_map[aisle_name] = rua_idx
    rua_idx += 1
  end

  # Coordenadas Spaciais 3D (X, Y, Z com Altura Real dos Níveis)
  x = col * (bw + 0.1.m)
  y = (ruas_map[aisle_name] * (bd + aisle)) + (listos_map[zone] * zone_gap)
  z = niv * (bh + vh)  # NÍVEIS VERTICAIS FIÉIS DA PLANILHA

  group = entities.add_group
  group.name = addr # Chave primária para o 3Dbi!

  g_ents = group.entities
  pts = [
    [x, y, z],
    [x + bw, y, z],
    [x + bw, y + bd, z],
    [x, y + bd, z]
  ]
  face = g_ents.add_face(pts)
  if face
    face.pushpull(-bh)
    mat = case status
          when (ENV['WAREHOUSE_AVAILABLE_STATUS'] || 'available') then m_livre
          when (ENV['WAREHOUSE_OCCUPIED_STATUS'] || 'occupied') then m_cheio
          when (ENV['WAREHOUSE_IMPACTED_STATUS'] || 'impacted') then m_imp
          else m_ano
          end
    group.material = mat
  end
  created_count += 1
end

model.commit_operation
puts "================================================================="
puts "Sucesso: \#{created_count} alvéolos 3D gerados com níveis verticais."
puts "================================================================="
