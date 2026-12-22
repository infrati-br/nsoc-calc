"""Composicao do preco no navegador: HA como parcela propria, impressao e janela Ver.

Monta um banco de teste com todas as migracoes, sobe a aplicacao real numa thread e confere:
- SOC com 2 nos: o HA e gravado como parcela propria e entra na mensalidade;
- SOC com no unico: nao ha HA e a mensalidade e so NOC + SOC + horas;
- impressao (interna e do cliente) e janela Ver mostram o passo a passo e o HA;
- nenhum erro de pagina.

Uso: python tests/e2e/composicao_navegador.py <porta>
"""
import asyncio
import json
import os
import sqlite3
import sys
import tempfile
import threading
import urllib.request

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, "tests", "e2e"))

from playwright.async_api import async_playwright  # noqa: E402
from werkzeug.serving import make_server  # noqa: E402

from app.config import Config  # noqa: E402
from app.web import create_app  # noqa: E402
from servidor_local import SqliteD1  # noqa: E402

MIGRACOES = ["schema.sql", "seed.sql", "migrations/002_parametrizacao.sql",
             "migrations/003_textos_neutros.sql", "migrations/004_tiers_setup.sql",
             "migrations/005_eventos_indexados.sql", "migrations/006_planilha.sql",
             "migrations/007_iot_ping.sql", "migrations/008_limpeza.sql",
             "migrations/009_wifi_equipamento.sql", "migrations/010_disco_v5.sql",
             "migrations/011_rotulo_dispositivos_rede.sql", "migrations/012_ha_replicas.sql"]

PORTA = int(sys.argv[1]) if len(sys.argv) > 1 else 8120
BASE = f"http://127.0.0.1:{PORTA}"


def criar_banco(caminho):
    con = sqlite3.connect(caminho)
    for f in MIGRACOES:
        con.executescript(open(os.path.join(RAIZ, f), encoding="utf-8").read())
    con.commit()
    con.close()


def subir_servidor(caminho):
    app = create_app(config=Config("a", "d", "k"), banco=SqliteD1(caminho))
    srv = make_server("127.0.0.1", PORTA, app)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def api(caminho):
    with urllib.request.urlopen(BASE + caminho) as r:
        return json.loads(r.read())


def ok(nome, cond, extra=""):
    print(("OK  " if cond else "FALHA ") + nome + (f"  ({extra})" if extra else ""))
    return bool(cond)


async def salvar_proposta(pg, cliente, nos):
    """Monta a cotacao na calculadora (SOC com `nos` nos do indexer) e salva pelo botao da tela."""
    await pg.goto(BASE + "/")
    await pg.wait_for_timeout(1200)
    await pg.fill("#cliente", cliente)
    await pg.evaluate("""(nos) => {
        document.getElementById('usaN').checked = true;
        document.getElementById('usaS').checked = true;
        document.getElementById('rep').value = String(nos);
        document.getElementById('wa0').value = 10;
        document.getElementById('wa1').value = 5;
        document.getElementById('wa2').value = 2;
        calc();
    }""", nos)
    await pg.evaluate("document.getElementById('salvarProp').click()")  # botao fica no ultimo passo do assistente
    await pg.wait_for_timeout(800)


async def main():
    erros = []
    falhas = 0
    with tempfile.TemporaryDirectory() as tmp:
        banco = os.path.join(tmp, "teste.db")
        criar_banco(banco)
        srv = subir_servidor(banco)
        try:
            async with async_playwright() as p:
                b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
                pg = await b.new_page(viewport={"width": 1280, "height": 900})
                pg.on("pageerror", lambda e: erros.append(str(e)))
                await pg.add_init_script("window.print = () => {};")

                await salvar_proposta(pg, "Cliente com HA", 2)
                await salvar_proposta(pg, "Cliente sem HA", 1)

                props = {p["cliente"]: p for p in api("/api/propostas")}
                com = json.loads(props["Cliente com HA"]["resultado"])
                sem = json.loads(props["Cliente sem HA"]["resultado"])
                pid_com = props["Cliente com HA"]["id"]
                pid_sem = props["Cliente sem HA"]["id"]

                # Wazuh: dados por tipo e totais gravados (nada zerado por falta de campo)
                wz = com["dimensionamento"]["wazuh"]
                falhas += not ok("Wazuh: GB por 90 dias do total > 0", (wz.get("gb_90d") or 0) > 0 or sum(t["gb_90d"] for t in wz["endpoints"]) > 0)
                falhas += not ok("Wazuh: dados do indexer > 0 e categorias > 0",
                                 (wz.get("dados_indexer_gb") or 0) > 0 and (wz.get("categorias_indexer") or 0) > 0)
                # proposta antiga (sem os campos novos) mostra a mensagem, e nao zero
                html_antigo = await pg.evaluate("""() => Composicao.dimensionamentoHTML({dimensionamento:{wazuh:{
                    modo:'recomendado', eps:10, replicas:1, vcpu:4, ram_gb:16, disco_gb:50, arquivo_gb:5,
                    endpoints:[{tipo:'Estações de trabalho', agentes:10, eps:1, gb_90d:4}]}}})""")
                falhas += not ok("proposta antiga: campo ausente aparece como 'não registrado', não zero",
                                 "não registrado nesta cotação" in html_antigo and ">0,0 GB<" not in html_antigo)
                falhas += not ok("Wazuh: cálculo por tipo mostra agentes × unitário",
                                 "10 agentes × 0,40 GB por agente" in html_antigo and "10 agentes × 0,10 EPS por agente" in html_antigo)

                ha = (com.get("composicao") or {}).get("ha")
                falhas += not ok("com 2 nós: HA gravado como parcela própria", ha is not None)
                if ha:
                    soma = com["mensal_noc"] + com["mensal_soc"] + com["horas_mes"] + ha["mensal"]
                    falhas += not ok("com 2 nós: mensalidade inclui o HA", abs(soma - com["mensalidade"]) < 0.02,
                                     f"{soma:.2f} x {com['mensalidade']:.2f}")
                    falhas += not ok("HA = custo OCI × fator de preço", abs(ha["mensal"] - ha["custo_oci"] * ha["fator_preco"]) < 0.02)
                    falhas += not ok("HA tem nós extras, vCPU, memória e disco",
                                     ha["nos_extras"] == 1 and ha["cpu_oci"] > 0 and ha["ram_oci"] > 0
                                     and ha["disco_rep_gb"] > 0 and ha["disco_sis_gb"] == 50)
                    soma_custo = ha["cpu_oci"] + ha["ram_oci"] + ha["disco_rep_oci"] + ha["disco_sis_oci"]
                    falhas += not ok("custo do HA = vCPU + memória + disco da réplica + disco de sistema",
                                     abs(soma_custo - ha["custo_oci"]) < 0.02, f"{soma_custo:.2f} x {ha['custo_oci']:.2f}")
                    # o custo do HA entra no custo interno salvo (senao a margem fica superestimada)
                    falhas += not ok("custo interno da proposta com HA inclui o custo do HA",
                                     abs((com["infra_soc"] - sem["infra_soc"]) - ha["custo_oci"]) < 0.02,
                                     f"diferenca {com['infra_soc'] - sem['infra_soc']:.2f} x HA {ha['custo_oci']:.2f}")

                falhas += not ok("com nó único: sem HA", (sem.get("composicao") or {}).get("ha") is None)
                soma_sem = sem["mensal_noc"] + sem["mensal_soc"] + sem["horas_mes"]
                falhas += not ok("sem HA: mensalidade = NOC + SOC + horas", abs(soma_sem - sem["mensalidade"]) < 0.02)

                # Impressao interna e do cliente, com HA
                await pg.goto(BASE + f"/?imprimir={pid_com}&modo=full")
                await pg.wait_for_function("document.getElementById('folha') && document.getElementById('folha').textContent.length > 200")
                texto_full = await pg.evaluate("document.getElementById('folha').textContent")
                falhas += not ok("impressão interna: passo a passo e HA", all(t in texto_full for t in
                    ["Como o valor foi montado", "Alta disponibilidade (HA) · SOC", "Valor do HA cobrado, por mês",
                     "Valor total do contrato", "Custo e margem (uso interno)"]))

                await pg.goto(BASE + f"/?imprimir={pid_com}&modo=exec")
                await pg.wait_for_function("document.getElementById('folha') && document.getElementById('folha').textContent.length > 200")
                texto_exec = await pg.evaluate("document.getElementById('folha').textContent")
                falhas += not ok("impressão do cliente: passo a passo e HA, sem custo",
                                 "Alta disponibilidade (HA) · SOC" in texto_exec and "Como o valor foi montado" in texto_exec
                                 and "Custo e margem" not in texto_exec)

                await pg.goto(BASE + f"/?imprimir={pid_sem}&modo=full")
                await pg.wait_for_function("document.getElementById('folha') && document.getElementById('folha').textContent.length > 200")
                texto_sem = await pg.evaluate("document.getElementById('folha').textContent")
                falhas += not ok("impressão sem HA: nenhum bloco de HA", "Alta disponibilidade" not in texto_sem)

                # Janela Ver, na tela de propostas
                await pg.goto(BASE + "/propostas")
                await pg.wait_for_timeout(900)
                await pg.click(f'button[data-ver="{pid_com}"]')
                await pg.wait_for_timeout(400)
                corpo = await pg.inner_text("#modalCorpo")
                falhas += not ok("janela Ver: passo a passo, HA e custo", all(t in corpo for t in
                    ["Como o valor foi montado", "Alta disponibilidade (HA) · SOC", "Custo e margem (uso interno)"]))
                falhas += not ok("janela Ver: tabela de validação com células da planilha",
                                 all(t in corpo for t in ["Tabela de validação manual", "D34", "B26", "C29"]))
                falhas += not ok("janela Ver: validação mostra o HA fora da planilha", "HA (não existe na planilha" in corpo)

                await pg.goto(BASE + f"/?imprimir={pid_com}&modo=full")
                await pg.wait_for_function("document.getElementById('folha') && document.getElementById('folha').textContent.length > 200")
                texto_val = await pg.evaluate("document.getElementById('folha').textContent")
                falhas += not ok("impressão interna: tabela de validação", "Tabela de validação manual" in texto_val)
                falhas += not ok("impressão do cliente: sem tabela de validação",
                                 "Tabela de validação manual" not in texto_exec)

                await b.close()
        finally:
            srv.shutdown()

    falhas += not ok("nenhum erro de página", not erros, "; ".join(erros)[:300])
    print("\nRESULTADO:", "TODOS PASSARAM" if falhas == 0 else f"{falhas} FALHA(S)")
    return 0 if falhas == 0 else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
