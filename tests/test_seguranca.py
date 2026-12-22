"""Testes de seguranca organizados pelo OWASP Top 10 (2021).

A01 controle de acesso      A06 componentes vulneraveis: ver pip-audit (fora do pytest)
A02 falhas criptograficas   A07 falhas de identificacao
A03 injecao                 A08 integridade de dados
A04 design inseguro         A09 log e monitoramento
A05 configuracao incorreta  A10 SSRF
"""
import json
import logging

import pytest

from app import d1 as modulo_d1
from app.config import Config
from app.web import create_app

JSON = "application/json"
DELETE_OK = {"X-Requested-With": "calc"}


def _put(c, url, corpo, ctype=JSON):
    return c.put(url, data=corpo if isinstance(corpo, str) else json.dumps(corpo), content_type=ctype)


# ---------- A01: controle de acesso ----------
def test_a01_delete_sem_cabecalho_de_protecao_recusado(cliente, banco):
    r = cliente.delete("/api/propostas/7")
    assert r.status_code == 400
    assert any(p["id"] == 7 for p in banco.propostas)  # nada foi apagado


def test_a01_delete_com_valor_errado_recusado(cliente, banco):
    r = cliente.delete("/api/propostas/7", headers={"X-Requested-With": "outro"})
    assert r.status_code == 400
    assert any(p["id"] == 7 for p in banco.propostas)


def test_a01_delete_com_cabecalho_correto_apaga(cliente, banco):
    r = cliente.delete("/api/propostas/7", headers=DELETE_OK)
    assert r.status_code == 200 and r.get_json()["excluidas"] == 1


def test_a01_id_de_proposta_nao_permite_caminho(cliente):
    for alvo in ["..%2Fparametros", "7/../../x", "%2e%2e"]:
        assert cliente.get("/api/propostas/" + alvo).status_code in (400, 404)


def test_a01_paginas_estaticas_so_por_nome_fixo(cliente):
    assert cliente.get("/parametros").status_code == 200
    assert cliente.get("/documentacao").status_code == 200
    for caminho in ["/static/../app/config.py", "/../../etc/passwd", "/static/parametros.html", "/app/web.py"]:
        r = cliente.get(caminho)
        assert r.status_code == 404
        assert "ACCESS" not in r.get_data(as_text=True) and "root:" not in r.get_data(as_text=True)


def test_a01_sem_cabecalhos_de_cors(cliente):
    r = cliente.get("/api/parametros", headers={"Origin": "https://site-malicioso.exemplo"})
    assert "Access-Control-Allow-Origin" not in r.headers


# ---------- A02: falhas criptograficas e vazamento de segredo ----------
def test_a02_hsts_e_no_store_nas_respostas(cliente):
    r = cliente.get("/api/parametros")
    assert "max-age=" in r.headers["Strict-Transport-Security"]
    assert r.headers["Cache-Control"] == "no-store"


def test_a02_erro_interno_nao_mostra_detalhe(banco):
    class Quebrado(type(banco)):
        def run(self, sql, params=()):
            raise RuntimeError("segredo-interno-XYZ token=abc")
    app = create_app(config=Config(cf_account="a", d1_db="d", cf_token="k"), banco=Quebrado())
    app.testing = False
    with app.test_client() as c:
        c.environ_base["HTTP_CF_ACCESS_AUTHENTICATED_USER_EMAIL"] = "a@b.c"
        r = c.get("/api/parametros")
    assert r.status_code == 500
    corpo = r.get_data(as_text=True)
    assert "segredo-interno" not in corpo and "token=" not in corpo and "Traceback" not in corpo


def test_a02_saude_nao_expoe_configuracao(cliente):
    corpo = cliente.get("/api/saude").get_data(as_text=True)
    assert "cf_token" not in corpo and "CF_API_TOKEN" not in corpo and "a1b2" not in corpo


def test_a02_token_do_banco_nao_aparece_em_nenhuma_pagina(banco):
    cfg = Config(cf_account="a", d1_db="d", cf_token="TOKEN-SECRETO-123")
    app = create_app(config=cfg, banco=banco)
    with app.test_client() as c:
        c.environ_base["HTTP_CF_ACCESS_AUTHENTICATED_USER_EMAIL"] = "a@b.c"
        for url in ["/", "/parametros", "/documentacao", "/api/saude", "/api/parametros"]:
            assert "TOKEN-SECRETO" not in c.get(url).get_data(as_text=True), url


# ---------- A03: injecao ----------
def test_a03_sql_em_chave_de_parametro_recusado_sem_executar(cliente, banco):
    r = _put(cliente, "/api/parametros", [{"chave": "split'; DROP TABLE parametros;--", "valor": 1}])
    assert r.status_code == 400
    assert not any("DROP" in sql for sql, _ in banco.chamadas)


def test_a03_sql_em_id_recusado(cliente, banco):
    assert cliente.get("/api/propostas/7 OR 1=1").status_code == 400
    assert cliente.delete("/api/propostas/1;DROP", headers=DELETE_OK).status_code == 400
    assert not any("OR 1=1" in str(p) or "DROP" in str(p) for _, p in banco.chamadas)


def test_a03_sql_em_cliente_vai_como_parametro_nunca_no_texto(cliente, banco):
    payload = "Acme'); DROP TABLE propostas;--"
    r = cliente.post("/api/propostas", data=json.dumps({"cliente": payload, "resultado": {}}), content_type=JSON)
    assert r.status_code == 200
    insercoes = [(sql, p) for sql, p in banco.chamadas if sql.startswith("INSERT INTO propostas")]
    assert insercoes and payload in insercoes[-1][1]
    assert payload not in insercoes[-1][0]


def test_a03_nome_de_tabela_nao_vem_do_usuario(cliente, banco):
    r = _put(cliente, "/api/tabelas/inventario'--", {"dados": [["a", "", 1, 0]]})
    assert r.status_code == 404  # chave fora da lista permitida


def test_a03_saida_html_escapa_nome_do_cliente_e_tabela():
    """Confere no codigo que as telas escapam o que vem do banco antes de montar HTML."""
    import re
    from pathlib import Path
    pasta = Path(__file__).resolve().parents[1] / "app" / "static"
    for nome in ["index.html", "parametros.html"]:
        texto = (pasta / nome).read_text(encoding="utf-8")
        for trecho in re.findall(r"innerHTML\s*=[^;]*", texto):
            assert "'+p.cliente+'" not in trecho, f"{nome}: cliente sem escape"
            assert "'+t[0]+'" not in trecho, f"{nome}: nome de grupo sem escape"


# ---------- A04: design inseguro (limites) ----------
def test_a04_corpo_grande_recusado_413(cliente):
    r = _put(cliente, "/api/parametros", "[" + '{"chave":"split","valor":1},' * 20000 + "]")
    assert r.status_code == 413


def test_a04_valores_absurdos_recusados(cliente):
    for valor in [1e13, -5, "1e9"]:
        assert _put(cliente, "/api/parametros", [{"chave": "split", "valor": valor}]).status_code == 400


def test_a04_tabela_com_linhas_demais_recusada(cliente):
    r = _put(cliente, "/api/tabelas/inventario", {"dados": [["g", "", 1, 0]] * 51})
    assert r.status_code == 400


# ---------- A05: configuracao incorreta ----------
def test_a05_headers_de_seguranca_em_pagina_e_api(cliente):
    for url in ["/", "/parametros", "/documentacao", "/api/parametros"]:
        r = cliente.get(url)
        assert r.headers["X-Frame-Options"] == "DENY", url
        assert r.headers["X-Content-Type-Options"] == "nosniff", url
        assert "default-src 'none'" in r.headers["Content-Security-Policy"], url
        assert r.headers["Referrer-Policy"] == "no-referrer", url


def test_a05_rota_inexistente_sem_pagina_de_erro_detalhada(cliente):
    r = cliente.get("/rota/que/nao/existe")
    assert r.status_code == 404
    assert "Traceback" not in r.get_data(as_text=True)


def test_a05_metodos_nao_previstos_recusados(cliente):
    assert cliente.post("/api/saude").status_code == 405


PAGINAS_HTML = ["/", "/parametros", "/propostas", "/tiers", "/graficos", "/documentacao"]


def test_a05_csp_sem_codigo_inline(cliente):
    csp = cliente.get("/").headers["Content-Security-Policy"]
    assert "script-src 'self'" in csp
    assert "style-src 'self'" in csp
    assert "unsafe-inline" not in csp


def test_a05_paginas_sem_script_nem_estilo_inline(cliente):
    for url in PAGINAS_HTML:
        html = cliente.get(url).get_data(as_text=True)
        assert "<script>" not in html, url
        assert "<style" not in html, url
        assert ' style="' not in html, url


def test_a05_recursos_so_js_e_css_da_pasta(cliente):
    r = cliente.get("/recursos/js/index.js")
    assert r.status_code == 200 and r.mimetype == "application/javascript"
    r = cliente.get("/recursos/css/utilitarios.css")
    assert r.status_code == 200 and r.mimetype == "text/css"
    assert cliente.get("/recursos/outro/index.js").status_code == 404
    assert cliente.get("/recursos/js/%2e%2e%2fweb.py").status_code == 404
    assert cliente.get("/recursos/js/nao_existe.js").status_code == 404
    assert cliente.patch("/api/parametros").status_code == 405


def test_a05_modo_debug_desligado():
    app = create_app(config=Config(cf_account="a", d1_db="d", cf_token="k"), banco=object())
    assert app.debug is False and app.testing is False


# ---------- A07: identificacao ----------
def test_a07_sem_identificacao_nao_quebra_e_registra_desconhecido(cliente, banco):
    cliente.environ_base.pop("HTTP_CF_ACCESS_AUTHENTICATED_USER_EMAIL", None)
    r = _put(cliente, "/api/parametros", [{"chave": "split", "valor": 33}])
    assert r.status_code == 200
    assert banco.auditoria[-1][3] == "desconhecido"


def test_a07_usuario_nao_pode_ser_enviado_pelo_corpo(cliente, banco):
    """Mass assignment: quem grava e sempre o cabecalho, nunca um campo do JSON."""
    r = _put(cliente, "/api/parametros", [{"chave": "split", "valor": 21, "usuario": "outra@pessoa.com"}])
    assert r.status_code == 200
    assert banco.auditoria[-1][3] == "walker@infrati.com.br"


# ---------- A08: integridade ----------
@pytest.mark.parametrize("ctype", ["text/plain", "application/x-www-form-urlencoded", "multipart/form-data"])
def test_a08_so_aceita_json_em_escrita(cliente, ctype):
    r = cliente.post("/api/propostas", data="cliente=x", content_type=ctype)
    assert r.status_code == 415


def test_a08_json_malformado_recusado(cliente):
    assert _put(cliente, "/api/parametros", "{nao-e-json").status_code == 400


def test_a08_proposta_com_lista_no_lugar_de_objeto(cliente):
    assert cliente.post("/api/propostas", data="[1,2]", content_type=JSON).status_code == 400


# ---------- A09: log e monitoramento ----------
def test_a09_erro_interno_e_registrado_no_log(banco, caplog):
    class Quebrado(type(banco)):
        def run(self, sql, params=()):
            raise RuntimeError("falha de teste")
    app = create_app(config=Config(cf_account="a", d1_db="d", cf_token="k"), banco=Quebrado())
    with app.test_client() as c, caplog.at_level(logging.ERROR, logger="noc_soc"):
        c.environ_base["HTTP_CF_ACCESS_AUTHENTICATED_USER_EMAIL"] = "a@b.c"
        c.get("/api/parametros")
    assert any("falha de teste" in r.getMessage() or "falha de teste" in str(r.exc_info) for r in caplog.records)


def test_a09_alteracao_de_parametro_fica_no_historico(cliente, banco):
    _put(cliente, "/api/parametros", [{"chave": "occ", "valor": 80}])
    assert banco.auditoria and banco.auditoria[-1][0] == "occ"


def test_a09_exclusao_de_proposta_e_auditada(cliente, banco):
    r = cliente.delete("/api/propostas/7", headers=DELETE_OK)
    assert r.status_code == 200 and r.get_json()["excluidas"] == 1
    assert banco.auditoria[-1][0] == "proposta:7"
    assert banco.auditoria[-1][3] == "walker@infrati.com.br"


def test_a09_exclusao_inexistente_nao_gera_registro(cliente, banco):
    antes = len(banco.auditoria)
    r = cliente.delete("/api/propostas/999999", headers=DELETE_OK)
    assert r.get_json()["excluidas"] == 0
    assert len(banco.auditoria) == antes


# ---------- A10: SSRF ----------
def test_a10_destino_do_d1_fixo_e_so_cloudflare():
    d = modulo_d1.D1("conta", "banco", "tok")
    assert d.url.startswith("https://api.cloudflare.com/client/v4/accounts/conta/d1/database/banco/")


def test_a10_entrada_do_usuario_nao_monta_url(cliente, banco):
    _put(cliente, "/api/parametros", [{"chave": "split", "valor": 12}])
    assert all(p is None or "http" not in str(p) for _, p in banco.chamadas)
