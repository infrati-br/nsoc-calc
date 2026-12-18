import json


def _json(c, metodo, url, corpo=None, **kw):
    return getattr(c, metodo)(url, data=json.dumps(corpo) if corpo is not None else None,
                              content_type="application/json", **kw)


def test_saude_responde(cliente):
    assert cliente.get("/api/saude").status_code == 200


def test_sem_identificacao_registra_desconhecido(cliente, banco):
    cliente.environ_base.pop("HTTP_CF_ACCESS_AUTHENTICATED_USER_EMAIL", None)
    _json(cliente, "put", "/api/parametros", [{"chave": "split", "valor": 40}])
    assert banco.auditoria[-1][3] == "desconhecido"


def test_pagina_tem_cabecalhos_de_seguranca(cliente):
    r = cliente.get("/")
    assert r.status_code == 200
    assert "frame-ancestors 'none'" in r.headers["Content-Security-Policy"]
    assert r.headers["X-Frame-Options"] == "DENY"
    assert "__LOGO_SRC__" not in r.get_data(as_text=True)
    assert "data:image/png;base64," in r.get_data(as_text=True)


def test_listar_parametros(cliente):
    r = cliente.get("/api/parametros")
    assert r.status_code == 200 and len(r.get_json()) == 2


def test_gravar_parametro_registra_auditoria(cliente, banco):
    r = _json(cliente, "put", "/api/parametros", [{"chave": "split", "valor": 40}])
    assert r.status_code == 200 and r.get_json() == {"alterados": 1}
    assert banco.auditoria == [("split", 50.0, 40.0, "walker@infrati.com.br")]


def test_parametro_desconhecido_400(cliente):
    r = _json(cliente, "put", "/api/parametros", [{"chave": "constructor", "valor": 1}])
    assert r.status_code == 400


def test_put_sem_json_415(cliente):
    r = cliente.put("/api/parametros", data="[]", content_type="text/plain")
    assert r.status_code == 415


def test_criar_e_listar_proposta(cliente, banco):
    r = _json(cliente, "post", "/api/propostas", {"cliente": "Unimed", "servico": "noc"})
    assert r.status_code == 200 and r.get_json()["id"] == 8
    assert cliente.get("/api/propostas").status_code == 200


def test_excluir_exige_cabecalho(cliente, banco):
    assert cliente.delete("/api/propostas/7").status_code == 400
    r = cliente.delete("/api/propostas/7", headers={"X-Requested-With": "calc"})
    assert r.status_code == 200 and r.get_json()["excluidas"] == 1


def test_excluir_id_invalido(cliente):
    r = cliente.delete("/api/propostas/abc", headers={"X-Requested-With": "calc"})
    assert r.status_code == 400


def test_proposta_inexistente_404(cliente):
    assert cliente.get("/api/propostas/999").status_code == 404


def test_rota_desconhecida_404(cliente):
    assert cliente.get("/api/nada").status_code == 404


def test_erro_interno_nao_vaza_detalhe(cliente, banco, monkeypatch):
    def quebra(*a, **k):
        raise RuntimeError("segredo do banco")
    monkeypatch.setattr(banco, "run", quebra)
    r = cliente.get("/api/parametros")
    assert r.status_code == 500
    assert "segredo" not in r.get_data(as_text=True)
