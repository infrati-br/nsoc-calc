"""A especificacao OpenAPI precisa refletir as rotas reais do app (nem a mais, nem a menos)."""
import json
import os
import re

import pytest

from app.config import Config
from app.web import VERSAO, create_app

CAMINHO = os.path.join(os.path.dirname(__file__), "..", "app", "openapi.json")
METODOS = ("get", "put", "post", "delete", "patch")


@pytest.fixture
def banco_com_access(banco):
    cfg = Config(cf_account="a", d1_db="d", cf_token="k", cf_access_team="time.cloudflareaccess.com", cf_access_aud="aud")
    app = create_app(config=cfg, banco=banco)
    app.testing = True
    with app.test_client() as c:
        yield c


@pytest.fixture
def spec():
    with open(CAMINHO, encoding="utf-8") as f:
        return json.load(f)


def _rotas_api(app):
    """Rotas /api/* do Flask, no formato da especificacao ({pid} em vez de <pid>)."""
    saida = {}
    for regra in app.url_map.iter_rules():
        if not regra.rule.startswith("/api/"):
            continue
        caminho = re.sub(r"<(?:[a-z]+:)?([a-zA-Z_][a-zA-Z0-9_]*)>", r"{\1}", regra.rule)
        metodos = {m.lower() for m in regra.methods} - {"head", "options"}
        saida.setdefault(caminho, set()).update(metodos)
    return saida


def _operacoes_spec(spec):
    saida = {}
    for caminho, item in spec["paths"].items():
        saida[caminho] = {m for m in item if m in METODOS}
    return saida


def test_versao_da_especificacao_bate_com_o_app(spec):
    assert spec["info"]["version"] == VERSAO


def test_toda_rota_api_do_app_esta_documentada(spec, cliente):
    rotas = _rotas_api(cliente.application)
    documentadas = _operacoes_spec(spec)
    faltando = {c: m - documentadas.get(c, set()) for c, m in rotas.items() if m - documentadas.get(c, set())}
    assert not faltando, f"rotas sem documentacao: {faltando}"


def test_nenhuma_operacao_documentada_deixou_de_existir(spec, cliente):
    rotas = _rotas_api(cliente.application)
    sobrando = {}
    for caminho, metodos in _operacoes_spec(spec).items():
        extra = metodos - rotas.get(caminho, set())
        if extra:
            sobrando[caminho] = extra
    assert not sobrando, f"documentado mas sem rota: {sobrando}"


def test_cada_operacao_tem_id_unico_e_respostas(spec):
    ids = []
    for caminho, item in spec["paths"].items():
        for m, op in item.items():
            if m not in METODOS:
                continue
            assert op.get("operationId"), f"{m} {caminho} sem operationId"
            assert op.get("responses"), f"{m} {caminho} sem respostas"
            ids.append(op["operationId"])
    assert len(ids) == len(set(ids)), "operationId repetido"


def _refs(no):
    if isinstance(no, dict):
        for k, v in no.items():
            if k == "$ref":
                yield v
            else:
                yield from _refs(v)
    elif isinstance(no, list):
        for v in no:
            yield from _refs(v)


def test_todas_as_referencias_existem(spec):
    for ref in _refs(spec):
        assert ref.startswith("#/"), ref
        no = spec
        for parte in ref[2:].split("/"):
            assert parte in no, f"referencia quebrada: {ref}"
            no = no[parte]


def test_endpoint_serve_a_mesma_especificacao(spec, cliente):
    r = cliente.get("/api/openapi.json")
    assert r.status_code == 200
    assert r.get_json() == spec


def test_especificacao_exige_acesso_como_as_demais_rotas(banco_com_access):
    # Com o Access configurado, a especificacao nao pode ser lida sem token.
    assert banco_com_access.get("/api/openapi.json").status_code == 401


def test_validador_oficial_da_openapi(spec):
    validador = pytest.importorskip("openapi_spec_validator")
    validador.validate(spec)


def test_resposta_real_do_calcular_tem_exatamente_os_campos_documentados(spec):
    # Usa o banco de teste do pentest (migracao 013 aplicada) e compara as chaves reais com o schema.
    from tests.test_pentest import BancoPentest

    cfg = Config(cf_account="a", d1_db="d", cf_token="k")
    app = create_app(config=cfg, banco=BancoPentest(migrado=True))
    app.testing = True
    with app.test_client() as c:
        corpo = {"modalidade": "gray", "itens": [{"alvo": "AD", "quantidade": 1}],
                 "projeto": {"reuniao": True, "reteste": True, "relatorio": True, "board": True}}
        r = c.post("/api/pentest/calcular", data=json.dumps(corpo), content_type="application/json")
    assert r.status_code == 200
    real = r.get_json()
    schema = spec["components"]["schemas"]["PentestResultado"]

    assert set(real) == set(schema["properties"]), "campos de topo diferem da especificacao"
    assert set(real["horas"]) == set(schema["properties"]["horas"]["properties"])
    assert set(real["linhas"][0]) == set(schema["properties"]["linhas"]["items"]["properties"])
    assert set(real["comparativo"][0]) == set(schema["properties"]["comparativo"]["items"]["properties"])
