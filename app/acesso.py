"""Valida o token que o Cloudflare Access envia em cada requisicao.

O Access coloca um JWT assinado no cabecalho Cf-Access-Jwt-Assertion (ou no cookie CF_Authorization).
A assinatura e conferida com as chaves publicas do time; o AUD precisa ser o da aplicacao; o emissor
precisa ser o dominio do time. Sem isso, qualquer cliente pode enviar o cabecalho com um e-mail qualquer.
"""
import jwt
from jwt import PyJWKClient

ALGORITMOS = ["RS256"]
_clientes: dict[str, PyJWKClient] = {}


def _jwks(team: str) -> PyJWKClient:
    # Chaves em cache por uma hora; o cliente baixa de novo quando aparece uma chave nova.
    if team not in _clientes:
        _clientes[team] = PyJWKClient(
            f"https://{team}/cdn-cgi/access/certs", cache_keys=True, lifespan=3600, timeout=10)
    return _clientes[team]


def validar(token: str, team: str, aud: str) -> dict:
    """Devolve as declaracoes do token (inclui 'email'). Levanta excecao se o token nao for valido."""
    chave = _jwks(team).get_signing_key_from_jwt(token)
    return jwt.decode(
        token,
        chave.key,
        algorithms=ALGORITMOS,
        audience=aud,
        issuer=f"https://{team}",
        options={"require": ["exp", "iat", "aud", "iss"]},
    )
