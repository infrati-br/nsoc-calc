"""Paridade da calculadora com a planilha Preco_base_NOC_SOC.xlsx.

Os valores esperados vêm da planilha Preco_base_NOC_SOC.xlsx (aba Calculadora), recalculada
no LibreOffice, em cenarios NOC somente, com o inventario de 466 dispositivos.
O banco e montado a partir de schema.sql + seed.sql + migracoes 002, 003, 004_tiers_setup,
005 e 006_planilha, e a pagina roda com a API simulada.

Uso: python tests/e2e/paridade_planilha.py   (precisa de google-chrome e playwright)
"""
import asyncio
import json
import os
import re
import sqlite3
import subprocess
import sys
import time

from playwright.async_api import async_playwright

RAIZ = os.path.join(os.path.dirname(__file__), "..", "..")
ESTATICO = os.path.join(RAIZ, "app", "static")
PORTA = 8766

# Quantidade e classe por grupo do levantamento (466 dispositivos).
# Classe: 0 servidor, 1 equipamento de rede, 2 nao conta. Wi-Fi muda conforme o cenario.
QUANT = {
    "Links de internet": 3, "Switches e roteadores": 120, "Firewalls": 2, "Wi-Fi (access points)": 130,
    "Servidores Windows": 100, "Servidores Linux": 60, "Sites e APIs": 50, "Bancos de dados": 1,
    "Serviços cloud": 0, "IoT e outros": 0,
}
CLASSE_FIXA = {"Links de internet": 1, "Switches e roteadores": 1, "Firewalls": 1,
               "Servidores Windows": 0, "Servidores Linux": 0, "Sites e APIs": 0,
               "Bancos de dados": 0, "Serviços cloud": 0, "IoT e outros": 2}  # padrao do inventario (migracao 006)

# Cenarios recalculados na planilha: (nome, tier, prazo, AP conta?, mensal, setup, total)
CENARIOS = [
    ("A: T2 36m, APs contam",      2, 36, True,  13330.07, 0.00,     479882.59),
    ("B: T3 36m, APs contam",      3, 36, True,  21328.12, 0.00,     767812.14),
    ("C: T2 36m, APs não contam",  2, 36, False, 11128.03, 0.00,     400609.13),
    ("D: T3 36m, APs não contam",  3, 36, False, 17804.85, 0.00,     640974.60),
    ("E: T3 24m, APs contam",      3, 24, True,  22513.01, 11256.51, 551568.75),
]
TOLERANCIA = 0.5  # R$; a planilha arredonda em centavos


def banco():
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    for f in ["schema.sql", "seed.sql", "migrations/002_parametrizacao.sql",
              "migrations/003_textos_neutros.sql", "migrations/004_tiers_setup.sql",
              "migrations/005_eventos_indexados.sql", "migrations/006_planilha.sql",
              "migrations/007_iot_ping.sql", "migrations/008_limpeza.sql",
              "migrations/009_wifi_equipamento.sql", "migrations/010_disco_v5.sql",
              "migrations/011_rotulo_dispositivos_rede.sql", "migrations/012_ha_replicas.sql"]:
        c.executescript(open(os.path.join(RAIZ, f), encoding="utf-8").read())
    return c


def brl(texto):
    return float(re.sub(r"[^0-9,\-]", "", texto).replace(",", "."))


async def rodar():
    c = banco()
    parametros = [dict(r) for r in c.execute(
        "SELECT chave, valor, unidade, grupo, rotulo, fonte, status, atualizado_em FROM parametros")]
    tabelas = [{"chave": r["chave"], "rotulo": r["rotulo"], "fonte": r["fonte"], "status": r["status"],
                "atualizado_em": r["atualizado_em"], "dados": json.loads(r["json"])}
               for r in c.execute("SELECT * FROM tabelas")]
    inventario = next(t["dados"] for t in tabelas if t["chave"] == "inventario")
    nomes = [linha[0] for linha in inventario]

    servidor = subprocess.Popen([sys.executable, "-m", "http.server", str(PORTA), "--bind", "127.0.0.1"],
                                cwd=ESTATICO, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)
    falhas = []
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
            pagina = await b.new_page()

            async def mock_param(rota):
                await rota.fulfill(status=200, content_type="application/json", body=json.dumps(parametros))

            async def mock_tab(rota):
                await rota.fulfill(status=200, content_type="application/json", body=json.dumps(tabelas))

            async def mock_recurso(rota):
                # scripts e estilos das telas vem de /recursos/<tipo>/<arquivo>, como na rota do app
                relativo = rota.request.url.split("/recursos/", 1)[1].split("?")[0]
                with open(os.path.join(ESTATICO, relativo), "rb") as f:
                    tipo = "text/css" if relativo.endswith(".css") else "application/javascript"
                    await rota.fulfill(status=200, content_type=tipo, body=f.read())

            await pagina.route("**/api/parametros", mock_param)
            await pagina.route("**/api/tabelas", mock_tab)
            await pagina.route("**/recursos/**", mock_recurso)

            for nome, tier, meses, ap, esp_m, esp_s, esp_t in CENARIOS:
                await pagina.goto(f"http://127.0.0.1:{PORTA}/index.html")
                await pagina.wait_for_timeout(900)
                await pagina.uncheck("#usaS")
                await pagina.select_option("#mo", str(meses))
                await pagina.select_option("#tn", str(tier - 1))
                await pagina.click('[data-passo="2"]')
                for i, nome_grupo in enumerate(nomes):
                    await pagina.fill(f"#q{i}", str(QUANT.get(nome_grupo, 0)))
                    classe = CLASSE_FIXA.get(nome_grupo, 2)
                    if nome_grupo == "Wi-Fi (access points)":
                        classe = 1 if ap else 2
                    await pagina.select_option(f"#c{i}", str(classe))
                await pagina.wait_for_timeout(250)
                await pagina.click('[data-passo="3"]')
                await pagina.wait_for_timeout(150)
                mensal = brl(await pagina.inner_text("#t_pr"))
                setup = brl(await pagina.inner_text("#t_su"))
                total = brl(await pagina.inner_text("#t_tcv"))
                ok = (abs(mensal - esp_m) <= TOLERANCIA and abs(setup - esp_s) <= TOLERANCIA
                      and abs(total - esp_t) <= TOLERANCIA)
                linha = (f"{'OK ' if ok else 'ERR'} {nome}: mensal {mensal:,.2f} (planilha {esp_m:,.2f}), "
                         f"setup {setup:,.2f} ({esp_s:,.2f}), total {total:,.2f} ({esp_t:,.2f})")
                print(linha)
                if not ok:
                    falhas.append(nome)
            await b.close()
    finally:
        servidor.terminate()
    print("RESULTADO:", "PARIDADE COM A PLANILHA" if not falhas else f"diferencas em {falhas}")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(rodar()))
