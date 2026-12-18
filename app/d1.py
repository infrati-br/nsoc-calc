"""Cliente do Cloudflare D1 pela API REST.

O banco continua o mesmo do Worker. Cada chamada e uma instrucao SQL com parametros.
"""
import requests


class D1:
    def __init__(self, conta: str, banco: str, token: str, sessao=None, timeout: float = 15):
        self.url = f"https://api.cloudflare.com/client/v4/accounts/{conta}/d1/database/{banco}/query"
        self.cabecalhos = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        self.sessao = sessao or requests
        self.timeout = timeout

    def run(self, sql: str, params=()):
        """Executa uma instrucao. Devolve (linhas, meta)."""
        r = self.sessao.post(
            self.url,
            json={"sql": sql, "params": list(params)},
            headers=self.cabecalhos,
            timeout=self.timeout,
        )
        try:
            corpo = r.json()
        except ValueError:
            raise RuntimeError("D1 respondeu sem JSON")
        if not r.ok or not corpo.get("success"):
            raise RuntimeError("D1: " + str(corpo.get("errors"))[:300])
        resultado = corpo["result"][0]
        return resultado.get("results") or [], resultado.get("meta") or {}
