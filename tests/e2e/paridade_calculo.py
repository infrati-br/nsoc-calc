"""Compara a calculadora antiga (Worker, valores fixos no JS) com a nova (tabelas no banco).

Os dois recebem os mesmos cenarios de entrada; cada campo de saida precisa ser igual.
Uso: python paridade_calculo.py <porta_nova> <porta_antiga> <caminho_db>
"""
import asyncio
import json
import sqlite3
import sys

from playwright.async_api import async_playwright

NOVA = f"http://127.0.0.1:{sys.argv[1]}/"
ANTIGA = f"http://127.0.0.1:{sys.argv[2]}/index.html"
DB = sys.argv[3]

# Todos os campos de saida que a calculadora antiga preenche (set('id', ...)).
SAIDAS = """meta mkmsg ociMsg rn_c rn_k rn_p rn_u rs_c rs_k rs_p rs_u rt_c rt_p t_mg t_pr t_su t_tcv
u_c u_m u_n u_sc u_se w_a w_b w_bc w_c w_cc w_d w_dc w_r w_rc w_t w_tt z_b z_bc z_c z_cc z_d z_dc
z_m z_px z_pxc z_r z_rc z_t z_tt""".split()
# "meta" e a linha de status do banco: mudou de proposito (sem contagem de pendencias). Nao e calculo.
SAIDAS = [k for k in SAIDAS if k != "meta"]

CENARIOS = {
    "padrao": [],
    "so_noc": [("click", "bS")],
    "so_soc": [("click", "bB")],
    "split_30": [("fill", "split", "30")],
    "inventario_alterado": [("fill", "q0", "200"), ("fill", "q3", "50"), ("sel", "l2", "0")],
    "localidades_e_meses": [("fill", "loc", "5"), ("fill", "mo", "24")],
    "wazuh_agentes": [("fill", "wa0", "300"), ("fill", "wa1", "40")],
    "intervalo_60s": [("fill", "iv", "60")],
    "archive_6_meses": [("sel", "arm", "6")],
    "ocupacao_70": [("fill", "occ", "70")],
    "cenario_grande": [("fill", "q0", "900"), ("fill", "q2", "300"), ("fill", "wa0", "5000"),
                       ("fill", "loc", "40"), ("fill", "iv", "30")],
}


def params_do_banco():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    linhas = [dict(r) for r in con.execute(
        "SELECT chave, valor, unidade, grupo, rotulo, fonte, status, atualizado_em FROM parametros")]
    con.close()
    return linhas


async def colher(pagina, url, cenario):
    await pagina.goto(url)
    await pagina.wait_for_timeout(1500)
    for acao in cenario:
        if acao[0] == "click":
            await pagina.click("#" + acao[1])
        elif acao[0] == "sel":
            await pagina.select_option("#" + acao[1], acao[2])
        else:
            await pagina.fill("#" + acao[1], acao[2])
        await pagina.wait_for_timeout(120)
    await pagina.wait_for_timeout(250)
    return await pagina.evaluate(
        """(ids) => Object.fromEntries(ids.map(i => [i, (document.getElementById(i)||{}).innerText ?? (document.getElementById(i)||{}).value ?? null]))""",
        SAIDAS)


async def main():
    falhas = []
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        pa = await b.new_page()
        async def mock(route):
            await route.fulfill(status=200, content_type="application/json", body=json.dumps(params_do_banco()))
        await pa.route("**/api/parametros", mock)
        for nome, cen in CENARIOS.items():
            antiga = await colher(pa, ANTIGA, cen)
            nova = await colher(await b.new_page(), NOVA, cen)
            diff = [k for k in SAIDAS if (antiga[k] or "").strip() != (nova[k] or "").strip()]
            if diff:
                falhas.append(nome)
                print(f"DIFERENCA {nome}:")
                for k in diff:
                    print(f"   {k}: antiga={antiga[k]!r}  nova={nova[k]!r}")
            else:
                print(f"OK {nome}: {len(SAIDAS)} campos iguais")
        await b.close()
    print("RESULTADO:", "PARIDADE TOTAL" if not falhas else f"diferencas em {falhas}")
    sys.exit(1 if falhas else 0)

asyncio.run(main())
