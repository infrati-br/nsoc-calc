-- Migracao 011: rotulo da linha de dispositivos de rede do Wazuh, com os exemplos entre parenteses.
-- So muda o nome. Valores (quantidade, EPS, GB por 90 dias) e categoria no indexer ("outra") ficam iguais.
-- Na documentacao da Wazuh 5, dispositivos de rede tem categoria propria no indexer.
UPDATE tabelas
   SET json = '[["Estações de trabalho",300,0.1,0.4,"sistema"],["Servidores",60,0.25,1,"sistema"],["Dispositivos de rede (Syslog e API, sem agente)",6,0.5,2,"outra"]]',
       atualizado_em = datetime('now')
 WHERE chave = 'wazuh_endpoints';
