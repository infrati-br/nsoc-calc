-- Migracao 003: textos de fonte neutros, sem linguagem de 'a medir' ou 'provisorio'.
-- Idempotente. Pode rodar antes ou depois da 002.

UPDATE parametros SET fonte = 'Parâmetro do modelo de dimensionamento' WHERE chave = 'lv0';
UPDATE parametros SET fonte = 'Parâmetro do modelo de dimensionamento' WHERE chave = 'lv1';
UPDATE parametros SET fonte = 'Parâmetro do modelo de dimensionamento' WHERE chave = 'lv2';
UPDATE parametros SET fonte = 'Parâmetro do modelo de dimensionamento' WHERE chave = 'iv';
UPDATE parametros SET fonte = 'Parâmetro do modelo de dimensionamento' WHERE chave = 'hdz';
UPDATE parametros SET fonte = 'Parâmetro do modelo de dimensionamento' WHERE chave = 'tdy';
UPDATE parametros SET fonte = 'Parâmetro do modelo de dimensionamento' WHERE chave = 'bkp';
UPDATE parametros SET fonte = 'Parâmetro do modelo de dimensionamento' WHERE chave = 'hprox';
UPDATE parametros SET fonte = 'Parâmetro do modelo de dimensionamento' WHERE chave = 'hn';
UPDATE parametros SET fonte = 'Parâmetro do modelo de dimensionamento' WHERE chave = 'hs';
UPDATE parametros SET fonte = 'Parâmetro do modelo de dimensionamento' WHERE chave = 'mo';
UPDATE parametros SET fonte = 'Parâmetro do modelo de dimensionamento' WHERE chave = 'evb';
UPDATE parametros SET fonte = 'Parâmetro do modelo de dimensionamento' WHERE chave = 'cmp';
UPDATE parametros SET fonte = 'Volume atual de atendimento, NOC' WHERE chave = 'cn';
UPDATE parametros SET fonte = 'Volume atual de atendimento, SOC' WHERE chave = 'cs';
UPDATE parametros SET fonte = 'Parâmetro comercial' WHERE chave = 'mk1';
UPDATE parametros SET fonte = 'Parâmetro comercial' WHERE chave = 'mk2';
UPDATE parametros SET fonte = 'Parâmetro comercial' WHERE chave = 'ms';
UPDATE parametros SET fonte = 'Parâmetro comercial' WHERE chave = 'margemin';
UPDATE parametros SET fonte = 'Parâmetro tributário' WHERE chave = 'tx';
UPDATE parametros SET fonte = 'Câmbio de referência' WHERE chave = 'fxr';
UPDATE parametros SET fonte = 'Interpolação entre as faixas vizinhas' WHERE chave = 'dsp2';
UPDATE parametros SET fonte = 'Convenção de cálculo' WHERE chave = 'dias_por_mes';
UPDATE parametros SET fonte = 'Wazuh Cloud: ponto intermediário da faixa de EPS' WHERE chave = 'dsl2';
