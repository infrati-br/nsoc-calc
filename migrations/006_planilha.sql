-- Migracao 006: precificacao igual a planilha Preco_base_NOC_SOC.xlsx (aba Tabela de precos).
-- O preco passa a ser por ativo, por mes, por tier, com volume, prazo, combo e setup da planilha.
-- Custo de time, infra e horas (tiers) ficam so para a margem interna.
-- Idempotente: INSERT OR IGNORE nas chaves; a classe do inventario so entra se a linha ainda tiver 4 campos.

-- 1) Cada grupo do inventario ganha a classe no preco: 0 = servidor/VM/nuvem, 1 = equipamento de rede, 2 = nao conta.
UPDATE tabelas
SET json = (
  SELECT json_group_array(
    json(json_insert(value, '$[4]',
      CASE json_extract(value, '$[0]')
        WHEN 'Servidores Windows' THEN 0
        WHEN 'Servidores Linux' THEN 0
        WHEN 'Sites e APIs' THEN 0
        WHEN 'Bancos de dados' THEN 0
        WHEN 'Serviços cloud' THEN 0
        WHEN 'Links de internet' THEN 1
        WHEN 'Switches e roteadores' THEN 1
        WHEN 'Firewalls' THEN 1
        WHEN 'Wi-Fi (access points)' THEN 2
        ELSE 2
      END)))
  FROM (SELECT value FROM json_each(tabelas.json) ORDER BY key)
),
rotulo = 'Inventário NOC: grupos, quantidades, complexidade e classe no preço',
atualizado_em = datetime('now')
WHERE chave = 'inventario' AND json_array_length(json, '$[0]') = 4;

-- 2) Tabela de precos, por ativo por mes (planilha, aba Tabela de precos).
INSERT OR IGNORE INTO parametros (chave, valor, unidade, grupo, rotulo, fonte, status) VALUES
('pn_srv_1', 28, 'R$/mes', 'preco', 'NOC T1: servidor, VM ou nuvem', 'Tabela de preços da planilha', 'fonte'),
('pn_srv_2', 50, 'R$/mes', 'preco', 'NOC T2: servidor, VM ou nuvem', 'Tabela de preços da planilha', 'fonte'),
('pn_srv_3', 80, 'R$/mes', 'preco', 'NOC T3: servidor, VM ou nuvem', 'Tabela de preços da planilha', 'fonte'),
('pn_eq_1', 14, 'R$/mes', 'preco', 'NOC T1: equipamento de rede', 'Tabela de preços da planilha', 'fonte'),
('pn_eq_2', 25, 'R$/mes', 'preco', 'NOC T2: equipamento de rede', 'Tabela de preços da planilha', 'fonte'),
('pn_eq_3', 40, 'R$/mes', 'preco', 'NOC T3: equipamento de rede', 'Tabela de preços da planilha', 'fonte'),
('pn_min_1', 1500, 'R$/mes', 'preco', 'NOC T1: mensalidade mínima', 'Tabela de preços da planilha', 'fonte'),
('pn_min_2', 3000, 'R$/mes', 'preco', 'NOC T2: mensalidade mínima', 'Tabela de preços da planilha', 'fonte'),
('pn_min_3', 6000, 'R$/mes', 'preco', 'NOC T3: mensalidade mínima', 'Tabela de preços da planilha', 'fonte'),
('ps_est_1', 16, 'R$/mes', 'preco', 'SOC T1: estação de trabalho', 'Tabela de preços da planilha', 'fonte'),
('ps_est_2', 30, 'R$/mes', 'preco', 'SOC T2: estação de trabalho', 'Tabela de preços da planilha', 'fonte'),
('ps_est_3', 48, 'R$/mes', 'preco', 'SOC T3: estação de trabalho', 'Tabela de preços da planilha', 'fonte'),
('ps_srv_1', 28, 'R$/mes', 'preco', 'SOC T1: servidor', 'Tabela de preços da planilha', 'fonte'),
('ps_srv_2', 50, 'R$/mes', 'preco', 'SOC T2: servidor', 'Tabela de preços da planilha', 'fonte'),
('ps_srv_3', 80, 'R$/mes', 'preco', 'SOC T3: servidor', 'Tabela de preços da planilha', 'fonte'),
('ps_log_1', 28, 'R$/mes', 'preco', 'SOC T1: outra fonte de log, sem agente', 'Tabela de preços da planilha', 'fonte'),
('ps_log_2', 50, 'R$/mes', 'preco', 'SOC T2: outra fonte de log, sem agente', 'Tabela de preços da planilha', 'fonte'),
('ps_log_3', 80, 'R$/mes', 'preco', 'SOC T3: outra fonte de log, sem agente', 'Tabela de preços da planilha', 'fonte'),
('ps_min_1', 2000, 'R$/mes', 'preco', 'SOC T1: mensalidade mínima', 'Tabela de preços da planilha', 'fonte'),
('ps_min_2', 4000, 'R$/mes', 'preco', 'SOC T2: mensalidade mínima', 'Tabela de preços da planilha', 'fonte'),
('ps_min_3', 8000, 'R$/mes', 'preco', 'SOC T3: mensalidade mínima', 'Tabela de preços da planilha', 'fonte');

-- 3) Desconto por volume: faixas por quantidade de ativos de cada servico (NOC e SOC separados).
INSERT OR IGNORE INTO parametros (chave, valor, unidade, grupo, rotulo, fonte, status) VALUES
('vol_lim_1', 100, 'ativos', 'volume', 'Fim da faixa 1 (de 1 a 100 ativos: sem desconto)', 'Faixas de volume da planilha', 'fonte'),
('vol_lim_2', 250, 'ativos', 'volume', 'Fim da faixa 2', 'Faixas de volume da planilha', 'fonte'),
('vol_lim_3', 500, 'ativos', 'volume', 'Fim da faixa 3', 'Faixas de volume da planilha', 'fonte'),
('vol_lim_4', 1000, 'ativos', 'volume', 'Fim da faixa 4 (acima disso, faixa 5)', 'Faixas de volume da planilha', 'fonte'),
('vol_desc_1', 10, '%', 'volume', 'Desconto acumulado na faixa 2 (101 a 250)', 'Faixas de volume da planilha', 'fonte'),
('vol_desc_2', 20, '%', 'volume', 'Desconto acumulado na faixa 3 (251 a 500)', 'Faixas de volume da planilha', 'fonte'),
('vol_desc_3', 30, '%', 'volume', 'Desconto acumulado na faixa 4 (501 a 1.000)', 'Faixas de volume da planilha', 'fonte'),
('vol_desc_4', 40, '%', 'volume', 'Desconto acumulado acima de 1.000', 'Faixas de volume da planilha', 'fonte');

-- 4) Prazo e setup, combo e comercial.
INSERT OR IGNORE INTO parametros (chave, valor, unidade, grupo, rotulo, fonte, status) VALUES
('prz_12', 0, '%', 'prazo', 'Desconto por prazo de 12 meses', 'Planilha, aba Tabela de precos', 'fonte'),
('prz_24', 5, '%', 'prazo', 'Desconto por prazo de 24 meses', 'Planilha, aba Tabela de precos', 'fonte'),
('prz_36', 10, '%', 'prazo', 'Desconto por prazo de 36 meses', 'Planilha, aba Tabela de precos', 'fonte'),
('setup_12', 1, 'mensalidades', 'prazo', 'Setup em 12 meses (quantas mensalidades)', 'Planilha, aba Tabela de precos', 'fonte'),
('setup_24', 0.5, 'mensalidades', 'prazo', 'Setup em 24 meses (quantas mensalidades)', 'Planilha, aba Tabela de precos', 'fonte'),
('setup_36', 0, 'mensalidades', 'prazo', 'Setup em 36 meses (quantas mensalidades)', 'Planilha, aba Tabela de precos', 'fonte'),
('desc_combo', 5, '%', 'comercial', 'Desconto para NOC e SOC juntos', 'Planilha, aba Tabela de precos', 'fonte'),
('desc_vend', 5, '%', 'comercial', 'Desconto máximo do vendedor (piso de negociação)', 'Planilha, aba Tabela de precos', 'fonte'),
('hora_esp', 210, 'R$/h', 'comercial', 'Hora de especialista, horário comercial', 'Planilha, aba Tabela de precos', 'fonte'),
('hora_emerg', 420, 'R$/h', 'comercial', 'Hora de emergência, 24x7', 'Planilha, aba Tabela de precos', 'fonte');

-- 5) Fontes de log do SOC: a tela de cotacao pede tres quantidades, igual a planilha.
UPDATE tabelas
SET json = '[["Estações de trabalho",300,0.1,0.4],["Servidores",60,0.25,1],["Outras fontes de log, sem agente",6,0.5,2]]',
    rotulo = 'SOC: fontes de dados (quantidade, eventos indexados por segundo e GB por 90 dias)',
    fonte = 'Levantamento do Walker e premissas da Wazuh 5',
    status = 'validar',
    atualizado_em = datetime('now')
WHERE chave = 'wazuh_endpoints';

-- 6) Remove o que nao e validado pela planilha: markup sobre custo e faixas de desconto por NVPS/EPS.
DELETE FROM parametros
WHERE chave IN ('mk1','mk2','ms','dnl1','dnl2','dnp1','dnp2','dnp3','dsl1','dsl2','dsp1','dsp2','dsp3');

-- 7) Grupos da tela de Parametros: preco (tabela e volume), prazo (prazo e setup), comercial (combo, alcada e horas).
UPDATE parametros SET grupo = 'comercial' WHERE chave IN ('hora_esp','hora_emerg','desc_combo','desc_vend');
