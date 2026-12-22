"""Politica de conteudo (CSP) no navegador: nenhuma pagina pode disparar bloqueio de script ou estilo.

Sobe a aplicacao real com um banco de teste, abre todas as telas e confere o console do navegador.
Qualquer "Content Security Policy" ou "Refused to" no console e falha.

Uso: python tests/e2e/csp_navegador.py <porta>
"""
import asyncio
import os
import sqlite3
import sys
import tempfile
import threading

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, "tests", "e2e"))

from playwright.async_api import async_playwright  # noqa: E402
from werkzeug.serving import make_server  # noqa: E402

from app.config import Config  # noqa: E402
from app.web import create_app  # noqa: E402
from servidor_local import SqliteD1  # noqa: E402
from composicao_navegador import MIGRACOES  # noqa: E402

PORTA = int(sys.argv[1]) if len(sys.argv) > 1 else 8140
BASE = f"http://127.0.0.1:{PORTA}"
PAGINAS = ["/", "/parametros", "/propostas", "/tiers", "/graficos", "/documentacao"]


def criar_banco(caminho):
    con = sqlite3.connect(caminho)
    for f in MIGRACOES:
        con.executescript(open(os.path.join(RAIZ, f), encoding="utf-8").read())
    con.commit()
    con.close()


async def main():
    violacoes = []
    with tempfile.TemporaryDirectory() as tmp:
        banco = os.path.join(tmp, "csp.db")
        criar_banco(banco)
        app = create_app(config=Config("a", "d", "k"), banco=SqliteD1(banco))
        srv = make_server("127.0.0.1", PORTA, app)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            async with async_playwright() as p:
                b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
                for caminho in PAGINAS:
                    pg = await b.new_page(viewport={"width": 1280, "height": 900})
                    pg.on("console", lambda m, c=caminho: violacoes.append((c, m.text))
                          if m.type == "error" and ("Content Security Policy" in m.text or "Refused to" in m.text) else None)
                    pg.on("pageerror", lambda e, c=caminho: violacoes.append((c, "erro de pagina: " + str(e))))
                    await pg.goto(BASE + caminho)
                    await pg.wait_for_timeout(1200)
                    if caminho == "/":
                        # a calculadora roda seus scripts (calculo, graficos, alertas) quando muda um valor
                        try:
                            await pg.evaluate("document.getElementById('usaN').checked = true; calc();")
                        except Exception as e:  # sem calc() a tela esta quebrada: conta como falha
                            violacoes.append((caminho, "calc() falhou: " + str(e).splitlines()[0]))
                        await pg.wait_for_timeout(300)
                    await pg.close()
                await b.close()
        finally:
            srv.shutdown()

    if violacoes:
        print("FALHA: bloqueios de CSP ou erros de pagina:")
        for pagina, texto in violacoes:
            print(f"  {pagina}: {texto[:200]}")
        return 1
    print(f"OK  {len(PAGINAS)} telas sem bloqueio de CSP nem erro de pagina")
    print("RESULTADO: TODOS PASSARAM")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
