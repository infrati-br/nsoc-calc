"""Validacao do token do Cloudflare Access.

As chaves do time sao trocadas por uma chave RSA gerada no teste, para nao depender da rede.
"""
import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from app import acesso
from app.config import Config
from app.web import create_app

TEAM = "infrati.cloudflareaccess.com"
AUD = "aud-de-teste"
CHAVE = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OUTRA_CHAVE = rsa.generate_private_key(public_exponent=65537, key_size=2048)


class JwksFalso:
    def get_signing_key_from_jwt(self, token):
        return SimpleNamespace(key=CHAVE.public_key())


@pytest.fixture(autouse=True)
def jwks_falso(monkeypatch):
    monkeypatch.setattr(acesso, "_jwks", lambda team: JwksFalso())


def gerar_token(chave=CHAVE, aud=AUD, iss=f"https://{TEAM}", email="walker@infrati.com.br", expira_em=3600):
    agora = int(time.time())
    corpo = {"aud": [aud], "iss": iss, "email": email, "iat": agora, "exp": agora + expira_em, "sub": "x"}
    return jwt.encode(corpo, chave, algorithm="RS256")


def app_com_access():
    cfg = Config(cf_account="a", d1_db="d", cf_token="k", cf_access_team=TEAM, cf_access_aud=AUD)
    return create_app(config=cfg, banco=object())


def test_token_valido_devolve_o_email():
    decl = acesso.validar(gerar_token(), TEAM, AUD)
    assert decl["email"] == "walker@infrati.com.br"


def test_sem_token_a_pagina_e_recusada():
    cliente = app_com_access().test_client()
    assert cliente.get("/").status_code == 401


def test_saude_continua_livre_para_o_healthcheck():
    cliente = app_com_access().test_client()
    assert cliente.get("/api/saude").status_code == 200


def test_token_valido_entra():
    cliente = app_com_access().test_client()
    r = cliente.get("/", headers={"Cf-Access-Jwt-Assertion": gerar_token()})
    assert r.status_code == 200


def test_token_no_cookie_do_access_tambem_vale():
    cliente = app_com_access().test_client()
    cliente.set_cookie("CF_Authorization", gerar_token())
    assert cliente.get("/").status_code == 200


def test_cabecalho_de_email_sem_token_nao_vale():
    # Era o caminho antigo: qualquer cliente conseguia enviar este cabecalho.
    cliente = app_com_access().test_client()
    r = cliente.get("/", headers={"Cf-Access-Authenticated-User-Email": "outra@infrati.com.br"})
    assert r.status_code == 401


def test_token_assinado_por_outra_chave_e_recusado():
    cliente = app_com_access().test_client()
    r = cliente.get("/", headers={"Cf-Access-Jwt-Assertion": gerar_token(chave=OUTRA_CHAVE)})
    assert r.status_code == 401


def test_token_de_outra_aplicacao_e_recusado():
    cliente = app_com_access().test_client()
    r = cliente.get("/", headers={"Cf-Access-Jwt-Assertion": gerar_token(aud="outra-app")})
    assert r.status_code == 401


def test_token_de_outro_emissor_e_recusado():
    cliente = app_com_access().test_client()
    r = cliente.get("/", headers={"Cf-Access-Jwt-Assertion": gerar_token(iss="https://outro.cloudflareaccess.com")})
    assert r.status_code == 401


def test_token_expirado_e_recusado():
    cliente = app_com_access().test_client()
    r = cliente.get("/", headers={"Cf-Access-Jwt-Assertion": gerar_token(expira_em=-60)})
    assert r.status_code == 401


def test_sem_configuracao_do_access_o_cabecalho_e_usado_so_em_desenvolvimento():
    cliente = create_app(config=Config(cf_account="a", d1_db="d", cf_token="k"), banco=object()).test_client()
    assert cliente.get("/").status_code == 200
