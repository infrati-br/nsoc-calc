"""Confere a conta da margem interna no navegador, contra a aplicacao real (banco de teste).

A margem e calculada no navegador. O teste le os valores que a tela mostra e refaz a conta
com os parametros vindos de /api/parametros:
  receita liquida = total do contrato x (1 - impostos)
  custo total     = custo mensal x meses + setup de implantacao (horas x custo por hora)
  margem          = (receita liquida - custo total) / receita liquida

Uso: python margem_navegador.py <porta>
"""
import asyncio
import json
import sys
import urllib.request

from playwright.async_api import async_playwright

BASE = f"http://127.0.0.1:{sys.argv[1]}"


def api(caminho):
    with urllib.request.urlopen(BASE + caminho) as r:
        return json.loads(r.read())


def num(texto):
    """'R$ 1.234,56', 'R$ -12,00' ou '-12,3%' para float."""
    t = texto.replace("R$", "").replace("%", "").replace("\u2212", "-").replace("\xa0", " ").strip()
    t = t.replace(".", "").replace(",", ".").replace(" ", "")
    return float(t)


def perto(a, b, tol):
    return abs(a - b) <= tol


async def main():
    par = {p["chave"]: float(p["valor"]) for p in api("/api/parametros")}
    resultados = []

    def ok(nome, cond, extra=""):
        resultados.append((nome, bool(cond), extra))

    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        pg = await b.new_page()
        erros = []
        pg.on("pageerror", lambda e: erros.append(str(e)))
        await pg.goto(BASE + "/")
        await pg.wait_for_timeout(1200)

        async def valores(horas, prazo):
            await pg.evaluate(
                "(() => { document.getElementById('mo').value = '%s';"
                " const h = document.getElementById('horas'); h.value = '%s';"
                " h.dispatchEvent(new Event('input', {bubbles: true})); calc(); })()" % (prazo, horas))
            await pg.wait_for_timeout(150)
            meses = int(await pg.evaluate("sel('mo',36)"))
            nOn = await pg.evaluate("usaN()")
            sOn = await pg.evaluate("usaS()")
            tN = await pg.evaluate("sel('tn')")
            tS = await pg.evaluate("sel('ts')")
            v = {
                "P": num(await pg.inner_text("#t_pr")),
                "tcv": num(await pg.inner_text("#t_tcv")),
                "liq": num(await pg.inner_text("#m_liq")),
                "custoM": num(await pg.inner_text("#m_custo")),
                "margem": num(await pg.inner_text("#t_mg")),
                "meses": meses, "nOn": nOn, "sOn": sOn, "tN": tN, "tS": tS,
                "legenda": await pg.eval_on_selector_all("#leg span", "els => els.map(e => e.textContent)"),
                "barra4": await pg.evaluate("document.getElementById('bc4').style.width"),
            }
            return v

        tx = par["tx"] / 100
        ch = par["ch"]

        # Caso 1: horas moderadas, prazo de 36 meses
        v = await valores(10, 36)
        liq_esperado = v["tcv"] * (1 - tx)
        ok("receita liquida = total x (1 - impostos)", perto(v["liq"], liq_esperado, 0.05),
           f"tela {v['liq']} x esperado {liq_esperado:.2f}")

        setup_custo = (par[f"setup_tier_t{v['tN'] + 1}"] * ch if v["nOn"] else 0) + \
                      (par[f"setup_tier_t{v['tS'] + 1}"] * ch if v["sOn"] else 0)
        custo_total = v["custoM"] * v["meses"] + setup_custo
        margem_esperada = (v["liq"] - custo_total) / v["liq"] * 100 if v["liq"] else 0
        ok("margem = (liquida - custo total) / liquida", perto(v["margem"], margem_esperada, 0.05),
           f"tela {v['margem']}% x esperado {margem_esperada:.2f}%")

        legenda = [num(t.split("R$")[-1].replace("R$", "")) if "R$" in t else 0 for t in v["legenda"]]
        ok("legenda da composicao tem quatro partes", len(legenda) == 4, str(v["legenda"]))
        if len(legenda) == 4:
            ok("partes da composicao somam o preco mensal",
               perto(sum(legenda), v["P"], 0.05), f"soma {sum(legenda):.2f} x preco {v['P']:.2f}")
            ok("ultima parte da composicao e a margem mensal do rotulo novo",
               "Margem mensal" in v["legenda"][3], v["legenda"][3])

        # Caso 2: custo da hora muito alto (so na memoria da pagina, sem gravar), margem negativa
        await pg.evaluate("PAR['ch'].valor = 5000; calc()")
        v2 = await valores(10, 36)
        ok("margem negativa aparece com sinal negativo na tela", v2["margem"] < 0, f"{v2['margem']}%")
        if len(v2["legenda"]) == 4:
            ok("legenda mostra a margem negativa (nao zera)",
               num(v2["legenda"][3].split("R$")[-1]) < 0, v2["legenda"][3])
        ok("barra da margem negativa fica em 0%", v2["barra4"] in ("0%", "0px", ""), v2["barra4"])

        await b.close()
        ok("sem erros de pagina", not erros, "; ".join(erros)[:200])

    falhas = [r for r in resultados if not r[1]]
    for nome, passou, extra in resultados:
        print(("OK  " if passou else "FALHA ") + nome + (f"  [{extra}]" if extra and not passou else ""))
    print("RESULTADO:", "MARGEM CONFERE" if not falhas else f"{len(falhas)} falha(s)")
    sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    asyncio.run(main())
