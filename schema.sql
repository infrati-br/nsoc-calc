CREATE TABLE IF NOT EXISTS parametros (
  chave TEXT PRIMARY KEY,
  valor REAL NOT NULL,
  unidade TEXT,
  grupo TEXT,
  rotulo TEXT,
  fonte TEXT,
  status TEXT NOT NULL DEFAULT 'validar',
  atualizado_em TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS auditoria (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  chave TEXT NOT NULL,
  valor_anterior REAL,
  valor_novo REAL,
  usuario TEXT,
  em TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_auditoria_chave ON auditoria (chave, em);

CREATE TABLE IF NOT EXISTS propostas (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  cliente TEXT NOT NULL,
  servico TEXT NOT NULL,
  entrada TEXT NOT NULL,
  parametros TEXT NOT NULL,
  resultado TEXT NOT NULL,
  criado_por TEXT,
  criado_em TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_propostas_data ON propostas (criado_em DESC);

-- Tabelas de fabricante e inventario (migracao 002)
CREATE TABLE IF NOT EXISTS tabelas (
  chave TEXT PRIMARY KEY,
  json TEXT NOT NULL,
  rotulo TEXT NOT NULL,
  fonte TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'validar',
  atualizado_em TEXT NOT NULL DEFAULT (datetime('now'))
);
