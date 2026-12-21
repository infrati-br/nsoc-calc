-- Migracao 008: remove o parametro sem uso. O cambio (fxr) convertia tabelas em US$;
-- as tabelas OCI ja estao em R$ (Lista OCI Brasil), entao nenhuma formula le este valor.
DELETE FROM parametros WHERE chave = 'fxr';
