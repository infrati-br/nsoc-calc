"""XSS armazenado: nome malicioso em tabela e em cliente nao pode executar na tela.

Uso: python xss_navegador.py <porta>
"""
import asyncio
import json
import sys
import urllib.request

from playwright.async_api import async_playwright

BASE = f"http://127.0.0.1:{sys.argv[1]}"
PAYLOAD = '<img src=x onerror="window.__xss=(window.__xss||0)+1">'


def enviar(metodo, caminho, corpo):
    req = urllib.request.Request(BASE + caminho, data=json.dumps(corpo).encode(), method=metodo,
                                 headers={"content-type": "application/json"})
    with urllib.request.urlopen(req) as r:
        return r.status


async def main():
    # Guarda o inventario atual para restaurar no fim (o teste nao pode sujar o banco).
    with urllib.request.urlopen(BASE + "/api/tabelas") as r:
        original = next(t["dados"] for t in json.loads(r.read()) if t["chave"] == "inventario")
    # Grava um grupo de inventario e um cliente com o payload.
    enviar("PUT", "/api/tabelas/inventario", {"dados": [[PAYLOAD, PAYLOAD, 5, 1]]})
    enviar("POST", "/api/propostas", {"cliente": PAYLOAD, "servico": "noc", "resultado": {"mensalidade": 1}})
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        pg = await b.new_page()
        erros = []
        pg.on("pageerror", lambda e: erros.append(str(e)))
        await pg.goto(BASE + "/")
        await pg.wait_for_timeout(1500)
        xss_inv = await pg.evaluate("window.__xss||0")
        texto_inv = await pg.inner_text("#inv")
        await pg.click("button[data-aba=resultado]")
        await pg.click("#verProp"); await pg.wait_for_timeout(600)
        xss_lista = await pg.evaluate("window.__xss||0")
        await b.close()
    enviar("PUT", "/api/tabelas/inventario", {"dados": original})  # restaura
    print("execucoes de script na calculadora:", xss_inv)
    print("execucoes de script na lista de propostas:", xss_lista)
    print("texto aparece como texto:", "<img" in texto_inv)
    ok = xss_inv == 0 and xss_lista == 0
    print("RESULTADO:", "XSS BLOQUEADO" if ok else "XSS EXECUTOU")
    sys.exit(0 if ok else 1)

asyncio.run(main())
