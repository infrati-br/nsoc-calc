-- Migracao 010: disco do SOC e do NOC pela matematica oficial (Wazuh 5 e Zabbix).
-- 1) Syslog e API, sem agente, viram categoria propria no indexer (estacoes e servidores ficam juntos).
-- 2) Eventos do Zabbix entram no disco (formula da documentacao: dias x eventos/s x 86400 x bytes).
-- 3) Sistema operacional e pacotes do indexer: 50 GB fixos, somados ao calculo.
INSERT OR IGNORE INTO parametros (chave, valor, unidade, grupo, rotulo, fonte, status) VALUES
('zbx_eventos_seg', 1, 'eventos/s', 'noc', 'Eventos do Zabbix por segundo', 'Zabbix: pior caso documentado de 1 evento por segundo', 'fonte'),
('zbx_dias_eventos', 365, 'dias', 'noc', 'Guardar os eventos do Zabbix por', 'Definido pelo Walker', 'validar'),
('zbx_bytes_evento', 330, 'bytes', 'formula', 'Bytes por evento guardado (Zabbix)', 'Zabbix: cerca de 330 bytes por evento', 'fonte'),
('zbx_tags_evento', 0, 'tags', 'formula', 'Tags por evento (Zabbix)', 'Sem levantamento: 0 até definir', 'validar'),
('zbx_bytes_tag', 100, 'bytes', 'formula', 'Bytes por tag do evento (Zabbix)', 'Zabbix: cerca de 100 bytes por tag', 'fonte'),
('wazuh_gb_sistema', 50, 'GB', 'formula', 'Espaço do sistema operacional e pacotes do indexer', 'Definido pelo Walker: sempre 50 GB', 'validar');

UPDATE tabelas
   SET json = '[["Estações de trabalho",300,0.1,0.4,"sistema"],["Servidores",60,0.25,1,"sistema"],["Syslog e API, sem agente",6,0.5,2,"outra"]]',
       rotulo = 'SOC: fontes de dados (quantidade, eventos indexados por segundo, GB por 90 dias e categoria no indexer)',
       atualizado_em = datetime('now')
 WHERE chave = 'wazuh_endpoints';
