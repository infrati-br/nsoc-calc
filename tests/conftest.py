import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest  # noqa: E402

from app.config import Config  # noqa: E402
from app.web import create_app  # noqa: E402


class BancoFalso:
    """Imita o D1: guarda linhas em memoria e registra as chamadas."""

    def __init__(self):
        self.parametros = [
            {"chave": "split", "valor": 50.0, "unidade": "%", "grupo": "time", "rotulo": "x",
             "fonte": "y", "status": "fonte", "atualizado_em": "2026-01-01"},
            {"chave": "occ", "valor": 85.0, "unidade": "%", "grupo": "time", "rotulo": "x",
             "fonte": "y", "status": "fonte", "atualizado_em": "2026-01-01"},
        ]
        self.propostas = [{"id": 7, "cliente": "Teste", "servico": "noc", "resultado": "{}",
                           "criado_por": "x", "criado_em": "2026-01-01"}]
        self.auditoria = []
        self.chamadas = []

    def run(self, sql, params=()):
        self.chamadas.append((sql, tuple(params)))
        s = " ".join(sql.split())
        if s.startswith("SELECT chave, valor"):
            return list(self.parametros), {}
        if s.startswith("UPDATE parametros"):
            novo, chave = params
            for p in self.parametros:
                if p["chave"] == chave:
                    p["valor"] = novo
            return [], {"changes": 1}
        if s.startswith("INSERT INTO auditoria"):
            self.auditoria.append(params)
            return [], {}
        if s.startswith("INSERT INTO propostas"):
            nid = max([p["id"] for p in self.propostas] + [0]) + 1
            self.propostas.append({"id": nid, "criado_por": params[-1]})
            return [], {"last_row_id": nid}
        if s.startswith("DELETE FROM propostas"):
            antes = len(self.propostas)
            self.propostas = [p for p in self.propostas if p["id"] != params[0]]
            return [], {"changes": antes - len(self.propostas)}
        if s.startswith("SELECT id, cliente"):
            return list(self.propostas), {}
        if s.startswith("SELECT * FROM propostas"):
            return [p for p in self.propostas if p["id"] == params[0]], {}
        if s.startswith("SELECT json FROM tabelas"):
            return ([{"json": '[["Links", "", 31, 0, 1]]'}] if params[0] == "inventario" else []), {}
        if s.startswith("SELECT a.chave"):
            return list(self.auditoria), {}
        raise AssertionError("SQL nao esperado: " + s)


@pytest.fixture
def banco():
    return BancoFalso()


@pytest.fixture
def cliente(banco):
    cfg = Config(cf_account="a", d1_db="d", cf_token="k")
    app = create_app(config=cfg, banco=banco)
    app.testing = True
    with app.test_client() as c:
        c.environ_base["HTTP_CF_ACCESS_AUTHENTICATED_USER_EMAIL"] = "walker@infrati.com.br"
        yield c
