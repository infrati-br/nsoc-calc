-- Migracao 009: access points Wi-Fi passam a contar como equipamento de rede
-- (classe 1), no mesmo preco dos switches e roteadores. Antes eram "nao conta".
-- Reconstroi o JSON do inventario, so mudando a classe do grupo Wi-Fi.
UPDATE tabelas
   SET json = (
       SELECT json_group_array(
           CASE WHEN json_extract(value, '$[0]') = 'Wi-Fi (access points)'
                THEN json_array(json_extract(value, '$[0]'), json_extract(value, '$[1]'),
                                json_extract(value, '$[2]'), json_extract(value, '$[3]'), 1)
                ELSE json(value)
           END)
       FROM json_each(tabelas.json)),
       atualizado_em = datetime('now')
 WHERE chave = 'inventario';
