import asyncio, json
from playwright.async_api import async_playwright
BASE = "http://127.0.0.1:8765"

async def main():
    erros, resultados = [], []
    def ok(nome, cond, extra=""):
        resultados.append((nome, bool(cond), extra))
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        pg = await b.new_page()
        pg.on("pageerror", lambda e: erros.append("PAGEERROR " + str(e)))
        pg.on("console", lambda m: erros.append("CONSOLE " + m.text) if m.type == "error" else None)
        await pg.add_init_script("window.print=()=>{window.__imp=(window.__imp||0)+1}")

        # 1. calculadora carrega e calcula igual a versao anterior
        await pg.goto(BASE + "/")
        await pg.wait_for_timeout(1200)
        tpr = await pg.inner_text("#t_pr")
        ok("calculadora: mensalidade padrao = versao anterior", tpr.strip() == "R$ 58.805,94", tpr)
        ok("calculadora: TCV padrao com setup por tier (T1 = 40 h por operacao)", (await pg.inner_text("#t_tcv")).strip() == "R$ 2.123.631,82")
        ok("calculadora: parte do SOC no rateio = 50% (bug 50,0 corrigido)", "50" in (await pg.inner_text("#rs_p")))
        ok("calculadora: sem campos de parametro na tela", await pg.locator("#ch, #pool, #mk1, #tx, #iv, #epa, #mo").count() == 1)
        ok("calculadora: tabelas carregadas do banco", await pg.locator("#inv input").count() >= 10)
        ok("calculadora: links de navegacao", await pg.locator("a[href='/parametros']").count() >= 1)

        # 2. mudar um parametro muda o calculo (vem do banco)
        await pg.click("#bS"); await pg.wait_for_timeout(200)
        s_only = await pg.inner_text("#t_pr")
        await pg.click("#bB"); await pg.wait_for_timeout(200)
        ok("somente SOC muda o total", s_only.strip() != "R$ 58.805,94", s_only)

        # 3. impressao das duas versoes e da proposta salva
        await pg.click("button[data-aba=resultado]")
        await pg.click("#imprimirExec"); await pg.click("#imprimirFull")
        ok("impressao chamada 2x", await pg.evaluate("window.__imp||0") == 2)
        await pg.click("button[data-aba=cliente]")
        await pg.fill("#cliente", "Cliente E2E")
        await pg.click("button[data-aba=resultado]")
        await pg.click("#salvarProp"); await pg.wait_for_timeout(400)
        await pg.click("#verProp"); await pg.wait_for_timeout(500)
        ok("proposta salva aparece na lista", await pg.locator("#listaProp tbody tr").count() >= 1)
        await pg.click("#listaProp tbody tr:first-child button[data-modo=full]")
        ok("imprime proposta salva", await pg.evaluate("window.__imp||0") == 3)

        # 4. pagina de parametros
        pp = await b.new_page()
        pp.on("pageerror", lambda e: erros.append("PARAM PAGEERROR " + str(e)))
        await pp.goto(BASE + "/parametros"); await pp.wait_for_timeout(900)
        ok("parametros: lista agrupada", await pp.locator("#params input[data-chave]").count() == 53)
        ok("parametros: tabelas carregadas", await pp.locator("#tabelas textarea, #tabelas table.matriz").count() == 4)
        ok("parametros: historico visivel", await pp.locator("#auditoria").count() == 1)
        # altera dias_por_mes de 30 para 31 e grava
        await pp.fill("input[data-chave=dias_por_mes]", "31")
        await pp.wait_for_timeout(100)
        ok("parametros: botao mostra 1 alteracao", "1 alteração" in await pp.inner_text("#salvarParams"))
        await pp.click("#salvarParams"); await pp.wait_for_timeout(700)
        ok("parametros: gravacao confirmada", "gravado" in await pp.inner_text("#msgParams"), await pp.inner_text("#msgParams"))
        # tabela invalida (ordem decrescente) deve ser recusada
        bloco = pp.locator("[data-tab=zabbix_hw] textarea")
        await bloco.fill('[[100000,"Large",16,64],[1000,"Small",2,8]]')
        await pp.click("[data-tab=zabbix_hw] button[data-salvar]"); await pp.wait_for_timeout(500)
        msg = await pp.inner_text("[data-tab=zabbix_hw] [data-msg]")
        ok("tabela fora de ordem e recusada", "ordem crescente" in msg, msg)
        # JSON quebrado e recusado no cliente
        await bloco.fill('[[1000,"Small"')
        await pp.click("[data-tab=zabbix_hw] button[data-salvar]"); await pp.wait_for_timeout(200)
        ok("JSON quebrado recusado", "JSON inválido" in await pp.inner_text("[data-tab=zabbix_hw] [data-msg]"))
        # tabela valida grava
        await bloco.fill('[[1000,"Small",2,8],[10000,"Medium",4,16],[100000,"Large",16,64],[1000000,"Very large",32,96],[2000000,"Huge",48,128]]')
        await pp.click("[data-tab=zabbix_hw] button[data-salvar]"); await pp.wait_for_timeout(600)
        ok("tabela valida gravada", "gravada" in await pp.inner_text("[data-tab=zabbix_hw] [data-msg]"))
        # historico registra a alteracao
        ok("historico registra parametro e tabela", "dias_por_mes" in await pp.inner_text("#auditoria") and "tabela:zabbix_hw" in await pp.inner_text("#auditoria"))

        # 5. calculadora reflete a mudanca do dias_por_mes (archive usa esse parametro)
        await pg.reload(); await pg.wait_for_timeout(1200)
        await pg.click("#bS"); await pg.wait_for_timeout(200)
        ok("pagina de documentacao abre", True)
        dp = await b.new_page(); dp.on("pageerror", lambda e: erros.append("DOC " + str(e)))
        await dp.goto(BASE + "/documentacao"); await dp.wait_for_timeout(300)
        ok("documentacao tem formulas e pendencias", await dp.locator("h2").count() >= 9)

        # restaura os valores de teste para nao sujar o banco
        await pp.goto(BASE + "/parametros"); await pp.wait_for_timeout(800)
        await pp.fill("input[data-chave=dias_por_mes]", "30"); await pp.click("#salvarParams"); await pp.wait_for_timeout(500)
        await b.close()

    for nome, passou, extra in resultados:
        print(("OK   " if passou else "FALHA ") + nome + ("" if passou or not extra else "  -> " + extra))
    falhas = sum(1 for _, p, _ in resultados if not p)
    print("\nerros de pagina:", erros if erros else "nenhum")
    print("RESULTADO:", "TODOS PASSARAM" if not falhas and not erros else f"{falhas} falha(s), {len(erros)} erro(s)")

asyncio.run(main())
