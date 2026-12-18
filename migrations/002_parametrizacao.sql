-- Parametrizacao completa: formulas em parametros, tabelas de fabricante e inventario em tabelas.
CREATE TABLE IF NOT EXISTS tabelas (
  chave TEXT PRIMARY KEY,
  json TEXT NOT NULL,
  rotulo TEXT NOT NULL,
  fonte TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'validar',
  atualizado_em TEXT NOT NULL DEFAULT (datetime('now'))
);

INSERT OR IGNORE INTO parametros (chave, valor, unidade, grupo, rotulo, fonte, status) VALUES
('zbx_bytes_valor', 90, 'bytes', 'formula', 'Bytes por valor numérico guardado (histórico do Zabbix)', 'Zabbix 7.4: cerca de 90 bytes por valor numérico', 'fonte'),
('zbx_bytes_trend', 90, 'bytes', 'formula', 'Bytes por item por hora (tendências do Zabbix)', 'Zabbix 7.4: cerca de 90 bytes por item por hora', 'fonte'),
('oci_vcpu_por_ocpu', 2, 'vCPU', 'formula', 'vCPU x86 por OCPU da OCI', 'OCI: 1 OCPU equivale a 2 vCPU em x86', 'fonte'),
('dias_por_mes', 30, 'dias', 'formula', 'Dias de um mês no cálculo do archive', 'Convenção de cálculo', 'validar'),
('wazuh_aio_limite', 25, 'agentes', 'formula', 'Limite de agentes para instalação tudo-em-um', 'Wazuh 5: tudo-em-um até 25 agentes', 'fonte'),
('wazuh_vcpu_min', 4, 'vCPU', 'formula', 'vCPU mínimo do indexer por nó', 'Wazuh 5: mínimo de 4 cores por nó', 'fonte'),
('wazuh_vcpu_rec', 8, 'vCPU', 'formula', 'vCPU recomendado do indexer por nó (acima do limite tudo-em-um)', 'Wazuh 5: recomendado 8 cores por nó', 'fonte'),
('wazuh_ram_min', 8, 'GB', 'formula', 'RAM mínima do indexer por nó', 'Wazuh 5: mínimo de 8 GB por nó', 'fonte'),
('wazuh_ram_rec', 16, 'GB', 'formula', 'RAM recomendada do indexer por nó (acima do limite tudo-em-um)', 'Wazuh 5: recomendado 16 GB por nó', 'fonte'),
('wazuh_gb_categoria', 40, 'GB', 'formula', 'Dados por categoria com dados no indexer', 'Wazuh 5: 40 GB por categoria', 'fonte'),
('wazuh_gb_cti', 1, 'GB', 'formula', 'Dados de inteligência de ameaças (CTI)', 'Wazuh 5: cerca de 1 GB de CTI', 'fonte'),
('wazuh_fator_disco', 1.5, 'x', 'formula', 'Fator de disco sobre os dados do indexer', 'Wazuh 5: disco igual a 1,5 vez os dados', 'fonte');

INSERT OR IGNORE INTO tabelas (chave, json, rotulo, fonte, status) VALUES
('inventario', '[["Links de internet","",31,0],["Switches e roteadores","",40,2],["Firewalls","",16,2],["Wi-Fi (access points)","",150,0],["Servidores Windows","",45,1],["Servidores Linux","",30,1],["Sites e APIs","",7,0],["Bancos de dados","",1,2],["Serviços cloud","contêineres, Kubernetes, bancos gerenciados",0,2],["IoT e outros","impressoras, CFTV, controle de acesso, catracas",123,0]]', 'Inventário NOC: grupos, quantidades e complexidade padrão', 'Levantamento do Walker com os itens reais do cliente', 'validar'),
('wazuh_endpoints', '[["Servidores",75,0.25,1],["Estações de trabalho",100,0.1,0.4],["Equipamentos de rede",25,0.5,2]]', 'SOC: tipos de endpoint (agentes, achados por segundo, GB por 90 dias)', 'Wazuh 5: achados e armazenamento por tipo de endpoint', 'validar'),
('zabbix_hw', '[[1000,"Small",2,8],[10000,"Medium",4,16],[100000,"Large",16,64],[1000000,"Very large",32,96]]', 'NOC: faixas de servidor Zabbix 7.4 (métricas, nome, vCPU, RAM GB)', 'Zabbix 7.4: requisitos de hardware por faixa', 'fonte'),
('zabbix_cloud', '[[50,"Nano",50],[100,"Micro",100],[250,"Small",250],[1000,"Medium",750],[2500,"Large",1875],[5000,"xLarge",2500],[10000,"2xLarge",5000]]', 'Referência: faixas do Zabbix Cloud (NVPS, nome, preço mensal em US$)', 'Zabbix Cloud: faixas e preços publicados', 'fonte');
