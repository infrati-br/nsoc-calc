-- Troca o termo "achados" por "eventos indexados" nos textos (rótulos e fontes).
-- Só altera texto: valores e fórmulas não mudam.
UPDATE parametros SET rotulo = REPLACE(rotulo, 'achados', 'eventos indexados'), fonte = REPLACE(fonte, 'achados', 'eventos indexados') WHERE rotulo LIKE '%achados%' OR fonte LIKE '%achados%';
UPDATE tabelas SET rotulo = REPLACE(rotulo, 'achados por segundo', 'eventos indexados por segundo'), fonte = REPLACE(fonte, 'achados por segundo', 'eventos indexados por segundo') WHERE rotulo LIKE '%achados%' OR fonte LIKE '%achados%';
UPDATE tabelas SET fonte = REPLACE(fonte, 'achados', 'eventos indexados') WHERE chave = 'wazuh_endpoints';
