import pytest

from app.d1 import D1


class _Resp:
    def __init__(self, corpo, ok=True):
        self._c, self.ok = corpo, ok

    def json(self):
        return self._c


class _Sessao:
    def __init__(self, resp):
        self.resp, self.enviado = resp, None

    def post(self, url, json, headers, timeout):
        self.enviado = (url, json, headers, timeout)
        return self.resp


def test_d1_monta_requisicao_e_devolve_linhas():
    s = _Sessao(_Resp({"success": True, "result": [{"results": [{"a": 1}], "meta": {"changes": 0}}]}))
    d = D1("conta", "banco", "token", sessao=s)
    linhas, meta = d.run("SELECT ?", (5,))
    url, corpo, headers, _ = s.enviado
    assert url.endswith("/accounts/conta/d1/database/banco/query")
    assert corpo == {"sql": "SELECT ?", "params": [5]}
    assert headers["Authorization"] == "Bearer token"
    assert linhas == [{"a": 1}]


def test_d1_erro_levanta_excecao():
    s = _Sessao(_Resp({"success": False, "errors": [{"message": "no such table"}]}, ok=False))
    with pytest.raises(RuntimeError):
        D1("c", "b", "t", sessao=s).run("SELECT 1")
