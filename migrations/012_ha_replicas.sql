-- Migracao 012: alta disponibilidade (HA) do indexer do SOC.
-- Com 2 ou 3 nos: cada no extra cobra vCPU, memoria e o disco de sistema (wazuh_gb_sistema);
-- a copia extra dos dados tambem entra. O valor do HA aparece a parte na composicao e o seu custo
-- entra no custo interno. Preco do HA = custo OCI x ha_fator_preco (1 = sem margem sobre a infra).
INSERT OR IGNORE INTO parametros (chave, valor, unidade, grupo, rotulo, fonte, status) VALUES
('wazuh_replicas', 1, 'cópias', 'soc', 'Cópias extras dos dados no indexer, com HA (normalmente 1; pode variar em ambientes complexos)', 'Padrão de 1 cópia extra quando o HA é selecionado (decisão do Walker)', 'ok'),
('ha_fator_preco', 1, 'x custo', 'comercial', 'Preço do HA sobre o custo OCI (1 = sem margem sobre a infra)', 'Decisão do Walker: sem margem sobre o HA; se for selecionado, o custo da infra é repassado', 'ok');
