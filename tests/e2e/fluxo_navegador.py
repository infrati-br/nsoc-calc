"""Fluxo completo da cotacao no navegador, contra a aplicacao real (banco de teste).

Uso: python fluxo_navegador.py <porta>
"""
import asyncio
import json
import sys
import urllib.request

from playwright.async_api import async_playwright

BASE = f"http://127.0.0.1:{sys.argv[1]}"
MENU = ["Nova cotação", "Propostas", "Tiers e escopo", "Pentest", "Preços e parâmetros", "Histórico", "Como funciona"]


def api(caminho):
    with urllib.request.urlopen(BASE + caminho) as r:
        return json.loads(r.read())


async def main():
    erros, resultados = [], []

    def ok(nome, cond, extra=""):
        resultados.append((nome, bool(cond), extra))

    # A tela de parametros nao mostra o grupo pentest (tem tela propria).
    parametros_no_banco = len([x for x in api("/api/parametros") if x["grupo"] != "pentest"])
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        pg = await b.new_page()
        pg.on("pageerror", lambda e: erros.append("PAGINA " + str(e)))
        pg.on("console", lambda m: erros.append("CONSOLE " + m.text) if m.type == "error" else None)
        await pg.add_init_script("window.print=()=>{window.__imp=(window.__imp||0)+1}")

        # 1. Passo 1: cliente e servicos
        await pg.goto(BASE + "/")
        await pg.wait_for_timeout(1200)
        ok("passo 1 aberto ao entrar", await pg.locator('[data-pane="1"]').is_visible())
        ok("menu tem as sete telas com o mesmo nome",
           [await pg.locator("nav.menu a").nth(i).inner_text() for i in range(7)] == MENU)
        ok("tiers carregados nos dois servicos", await pg.locator("#tn option").count() == 3 and await pg.locator("#ts option").count() == 3)
        ok("add-ons aparecem para o tier escolhido", await pg.locator("#addN input").count() >= 1)
        ok("parametros nao sao campos editaveis na cotacao",
           await pg.locator("input[id=ch], input[id=pool], input[id=tx], input[id=pn_srv_1]").count() == 0)

        # 2. Passo 2: quantidades
        await pg.click('[data-passo="2"]'); await pg.wait_for_timeout(200)
        ok("passo 2 mostra inventario e fontes de log",
           await pg.locator("#invCorpo tr").count() >= 10 and await pg.locator("#wzCols input").count() == 3)
        ok("inventario mostra a classe no preco",
           await pg.locator("#invCorpo select[id^=c]").count() >= 10)

        # 3. Passo 3: preco e totais
        await pg.click('[data-passo="3"]'); await pg.wait_for_timeout(200)
        mensal_ambos = await pg.inner_text("#t_pr")
        ok("preco mostra mensalidade positiva", mensal_ambos.strip() not in ("", "R$ 0,00"), mensal_ambos)
        ok("cartoes de NOC e SOC com tabela de preco", (await pg.inner_text("#pNtab")).startswith("R$") and (await pg.inner_text("#pStab")).startswith("R$"))
        ok("piso de negociacao aparece", (await pg.inner_text("#t_piso")).startswith("R$"))

        # Somente NOC muda o total
        await pg.click('[data-passo="1"]'); await pg.uncheck("#usaS"); await pg.wait_for_timeout(200)
        ok("passo 3 com so NOC esconde o cartao de SOC", not await pg.locator('[data-pane="3"] .servico[data-svc-bloco="soc"]').is_visible())
        await pg.click('[data-passo="3"]'); await pg.wait_for_timeout(200)
        so_noc = await pg.inner_text("#t_pr")
        ok("somente NOC muda o total", so_noc != mensal_ambos, so_noc)
        await pg.click('[data-passo="1"]'); await pg.check("#usaS")
        await pg.click('[data-passo="3"]'); await pg.wait_for_timeout(200)
        ok("voltar a NOC e SOC restaura o total", (await pg.inner_text("#t_pr")) == mensal_ambos)

        # Sem servico nao segue
        await pg.click('[data-passo="1"]'); await pg.uncheck("#usaN"); await pg.uncheck("#usaS"); await pg.wait_for_timeout(150)
        ok("sem servico, a tela avisa", await pg.locator("#semServico").is_visible())
        await pg.check("#usaN"); await pg.check("#usaS"); await pg.wait_for_timeout(150)
        await pg.click('[data-passo="3"]'); await pg.wait_for_timeout(150)

        # 4. Passo 4: custo e margem, so para uso interno
        await pg.click('[data-passo="4"]'); await pg.wait_for_timeout(200)
        ok("passo 4 avisa que nao vai para o cliente", "não vai para o cliente" in (await pg.inner_text('[data-pane="4"] .note')).lower())
        ok("margem aparece no passo 4", (await pg.inner_text("#t_mg")).endswith("%"))

        # 5. Salvar, listar, reabrir e imprimir
        await pg.click('[data-passo="1"]'); await pg.fill("#cliente", "Cliente E2E")
        await pg.click('[data-passo="3"]'); await pg.wait_for_timeout(150)
        await pg.click("#salvarProp"); await pg.wait_for_timeout(500)
        await pg.click("#verProp"); await pg.wait_for_timeout(500)
        ok("cotacao salva aparece na lista", await pg.locator("#listaProp tbody tr").count() >= 1)
        await pg.click("#listaProp tbody tr:first-child button[data-modo=full]")
        ok("imprime versao interna da salva", await pg.evaluate("window.__imp||0") == 1)
        await pg.click("#imprimirExec"); await pg.click("#imprimirFull")
        ok("imprime visao do cliente e versao interna", await pg.evaluate("window.__imp||0") == 3)
        await pg.reload(); await pg.wait_for_timeout(1000)
        await pg.click('[data-passo="3"]'); await pg.click("#verProp"); await pg.wait_for_timeout(400)
        await pg.click("#listaProp tbody tr:first-child button[data-carregar]"); await pg.wait_for_timeout(400)
        ok("reabrir cotacao restaura o cliente", (await pg.input_value("#cliente")) == "Cliente E2E")
        ok("reabrir mostra aviso de cotacao aberta", await pg.locator("#bannerProp").is_visible())

        # 6. Paginas
        tp = await b.new_page(); tp.on("pageerror", lambda e: erros.append("TIERS " + str(e)))
        await tp.goto(BASE + "/tiers"); await tp.wait_for_timeout(900)
        ok("tiers: somente leitura, com comparacao NOC e SOC", await tp.locator("select[data-campo], #ed-noc, #ed-soc").count() == 0 and await tp.locator("#cmp-noc table").count() == 1 and await tp.locator("#cmp-soc table").count() == 1)
        await tp.close()
        pp = await b.new_page()
        pp.on("pageerror", lambda e: erros.append("PARAMETROS " + str(e)))
        await pp.goto(BASE + "/parametros"); await pp.wait_for_timeout(900)
        ok("parametros: uma linha por parametro do banco",
           await pp.locator("#params input[data-chave]").count() == parametros_no_banco,
           f"{await pp.locator('#params input[data-chave]').count()} de {parametros_no_banco}")
        ok("parametros: grupo de preco por ativo existe", await pp.locator("#g-preco").count() == 1)
        ok("parametros: tabelas de inventario, tiers e fabricantes (sem pentest)", await pp.locator("#tabelas [data-tab]").count() == 6)
        ok("parametros: matrizes de tiers editaveis (NOC e SOC)", await pp.locator("table[data-matriz=tiers_noc]").count() == 1 and await pp.locator("table[data-matriz=tiers_soc]").count() == 1)
        await pp.fill("input[data-chave=dias_por_mes]", "31"); await pp.wait_for_timeout(100)
        ok("parametros: botao mostra 1 alteracao", "1 alteração" in await pp.inner_text("#salvarParams"))
        await pp.click("#salvarParams"); await pp.wait_for_timeout(700)
        ok("parametros: gravacao confirmada", "gravado" in await pp.inner_text("#msgParams"))
        await pp.fill("input[data-chave=dias_por_mes]", "30"); await pp.click("#salvarParams"); await pp.wait_for_timeout(500)

        dp = await b.new_page(); dp.on("pageerror", lambda e: erros.append("DOCUMENTACAO " + str(e)))
        await dp.goto(BASE + "/documentacao"); await dp.wait_for_timeout(300)
        ok("documentacao abre com as secoes", await dp.locator("h2").count() >= 6)
        await b.close()

    for nome, passou, extra in resultados:
        print(("OK   " if passou else "FALHA ") + nome + ("" if passou or not extra else "  -> " + extra))
    falhas = sum(1 for _, p, _ in resultados if not p)
    print("\nerros de pagina:", erros if erros else "nenhum")
    print("RESULTADO:", "TODOS PASSARAM" if not falhas and not erros else f"{falhas} falha(s), {len(erros)} erro(s)")
    sys.exit(0 if not falhas and not erros else 1)


asyncio.run(main())
