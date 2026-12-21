-- Migracao 007: IoT como categoria abrangente, monitorada por ping e teste de porta.
-- Ganha um nivel de complexidade proprio (3), com poucas metricas por dispositivo, e continua fora do preco (classe 2).
-- Idempotente: INSERT OR IGNORE na chave; o inventario so muda se o grupo IoT ainda estiver com o nome antigo.

-- 1) Metricas por dispositivo IoT: ping (disponibilidade e latencia) e teste de porta (abre e fecha a conexao).
INSERT OR IGNORE INTO parametros (chave, valor, unidade, grupo, rotulo, fonte, status) VALUES
('lv3', 2, 'metricas', 'noc', 'Métricas por dispositivo IoT (ping e teste de porta)', 'Perfil de monitoramento IoT informado pelo Walker', 'validar');

-- 2) Grupo IoT: nome abrangente, complexidade 3 (IoT: ping e porta) e classe 2 (nao conta no preco).
UPDATE tabelas
SET json = (
  SELECT json_group_array(
    json(CASE WHEN json_extract(value, '$[0]') = 'IoT e outros'
      THEN json_array('IoT e dispositivos conectados',
                      'impressoras, CFTV, controle de acesso, catracas, sensores; monitorados por ping e teste de porta',
                      json_extract(value, '$[2]'), 3, 2)
      ELSE json(value) END)
  )
  FROM (SELECT value FROM json_each(tabelas.json) ORDER BY key)
),
rotulo = 'Inventário NOC: grupos, quantidades, complexidade e classe no preço',
atualizado_em = datetime('now')
WHERE chave = 'inventario' AND EXISTS (
  SELECT 1 FROM json_each(tabelas.json) WHERE json_extract(value, '$[0]') = 'IoT e outros'
);
