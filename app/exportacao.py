"""Exporta uma proposta salva para Excel executivo e editavel.

Duas versoes:
- cliente: resumo, composicao de preco, escopo de hosts (com metricas) e atividades por tier.
- interno: tudo acima, mais dimensionamento de infraestrutura, custo, margem e parametros.

Metricas, NVPS, EPS e totais sao formulas: ao mudar uma quantidade no Excel, o volume se atualiza.
O preco NAO e recalculado no Excel: a regra de preco fica no sistema.
Proposta salva antes do dimensionamento detalhado sai com os trechos marcados como nao registrados.
"""
import io
import json
import re
import unicodedata
from datetime import datetime

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

MODOS = ("cliente", "interno")
SERV = {"both": "NOC e SOC", "noc": "NOC", "soc": "SOC"}
NIVEIS = ["Simples", "Médio", "Complexo", "IoT: ping e porta"]
CLASSES = {0: "Servidor / VM", 1: "Equipamento de rede", 2: "Não conta"}
NAO_REGISTRADO = "não registrado nesta cotação (reabra e salve de novo)"

FMT_BRL = '"R$" #,##0.00'
FMT_NUM = "#,##0.00"
FMT_INT = "#,##0"
FMT_PCT = "0.0%"

NAVY = "1F3A5F"
AZUL = "E8EEF5"
CINZA = "F3F4F6"
TXT_CINZA = "6B7280"
BORDA_INF = Border(bottom=Side(style="thin", color=NAVY))
BORDA_TOT = Border(top=Side(style="thin", color=NAVY))


# ---------- escrita de celulas ----------
def _valor(ws, ref, valor, fmt=None, negrito=False, fundo=None, cor=None, tam=None, alinhar=None):
    """Valor digitado ou vindo de dados. Texto que comeca com '=' vira texto, nunca formula."""
    c = ws[ref]
    c.value = valor
    if isinstance(valor, str) and valor.startswith("="):
        c.data_type = "s"
    if fmt:
        c.number_format = fmt
    if negrito or cor or tam:
        c.font = Font(bold=negrito, color=cor, size=tam or 11)
    if fundo:
        c.fill = PatternFill("solid", fgColor=fundo)
    if alinhar:
        c.alignment = Alignment(horizontal=alinhar, vertical="center", wrap_text=True)
    return c


def _f(ws, ref, formula, fmt=None, negrito=False, fundo=None, cor=None, tam=None, alinhar=None):
    """Formula escrita pelo proprio sistema."""
    c = _valor(ws, ref, formula, fmt, negrito, fundo, cor, tam, alinhar)
    c.data_type = "f"
    return c


def _banda(ws, linha, texto, ultima_coluna):
    ws.merge_cells(f"A{linha}:{ultima_coluna}{linha}")
    c = _valor(ws, f"A{linha}", texto, negrito=True, fundo=NAVY, cor="FFFFFF", tam=14)
    c.alignment = Alignment(vertical="center")
    ws.row_dimensions[linha].height = 26


def _secao(ws, linha, texto, ultima_coluna):
    _valor(ws, f"A{linha}", texto, negrito=True, cor=NAVY, tam=12)
    for i in range(1, _indice(ultima_coluna) + 1):
        ws[f"{get_column_letter(i)}{linha}"].border = BORDA_INF


def _cab(ws, linha, titulos, alinhamentos=None):
    for i, t in enumerate(titulos, start=1):
        alin = alinhamentos[i - 1] if alinhamentos else ("left" if i == 1 else "right")
        _valor(ws, f"{get_column_letter(i)}{linha}", t, negrito=True, fundo=AZUL, alinhar=alin)


def _nota(ws, ref, texto):
    _valor(ws, ref, texto, cor=TXT_CINZA, tam=9)


def _total_linha(ws, linha, ncols):
    for i in range(1, ncols + 1):
        c = ws[f"{get_column_letter(i)}{linha}"]
        c.fill = PatternFill("solid", fgColor=CINZA)
        c.border = BORDA_TOT
        c.font = Font(bold=True)


def _indice(letra):
    return ord(letra) - ord("A") + 1


def _tela(ws, larguras):
    ws.sheet_view.showGridLines = False
    for col, w in larguras.items():
        ws.column_dimensions[col].width = w
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.page_setup.orientation = "landscape"


def _data(criado_em):
    try:
        return datetime.strptime(str(criado_em)[:19], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return datetime.now()


def _slug(texto: str) -> str:
    ascii_ = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode()
    s = re.sub(r"[^A-Za-z0-9]+", "-", ascii_).strip("-")
    return (s[:40] or "cliente").lower()


def nome_arquivo(pid: int, cliente: str, modo: str) -> str:
    return f"Proposta_{pid}_{_slug(cliente)}_{modo}.xlsx"


# ---------- dados ----------
def _contexto(p, res, ent, par, dim):
    servico = p["servico"] if p["servico"] in SERV else "both"
    iv = (dim or {}).get("intervalo_s") or par.get("iv") or 60
    if dim and dim.get("grupos"):
        grupos = dim["grupos"]
    else:
        grupos = [{"grupo": d.get("grupo", ""), "descricao": "", "qtd": d.get("qtd", 0),
                   "nivel": d.get("nivel", ""), "classe": d.get("classe", 2)}
                  for d in ent.get("dispositivos") or []]
    if dim and (dim.get("wazuh") or {}).get("endpoints") is not None:
        endpoints = dim["wazuh"]["endpoints"]
    else:
        endpoints = [{"tipo": a.get("tipo", ""), "agentes": a.get("agentes", 0), "eps": None, "gb_90d": None}
                     for a in ent.get("agentes") or []]
    return {
        "servico": servico,
        "tem_noc": servico != "soc",
        "tem_soc": servico != "noc",
        "iv": iv, "grupos": grupos, "endpoints": endpoints,
        "dim": dim, "res": res, "par": par,
    }


def _metrica_item(par, nivel):
    idx = NIVEIS.index(nivel) if nivel in NIVEIS else 0
    return par.get(f"lv{idx}") or 0


def _situacao(item) -> str:
    _, _, status, texto, selecionado = item
    if status == "addon":
        return "Add-on contratado · cobrado à parte" if selecionado else "Add-on · cobrado à parte, não contratado"
    if status == "nao":
        return "Não incluso"
    return texto if texto and texto != "Incluso" else "Incluso"


# ---------- abas ----------
def _composicao(ws, c, p, pid):
    res = c["res"]
    _banda(ws, 1, "Composição de preço", "E")
    _nota(ws, "A2", f"Cotação nº {pid} · {p['cliente'] or 'cliente não informado'}")
    _valor(ws, "A4", "Prazo do contrato (meses)", negrito=True)
    _valor(ws, "B4", res.get("meses") or 0, FMT_INT, alinhar="right")
    prazo = "B4"

    _cab(ws, 6, ["Serviço", "Mensalidade (R$/mês)", "Setup (R$, uma vez)"])
    linhas = []
    if c["tem_noc"]:
        linhas.append(("NOC, monitoramento de infraestrutura (Zabbix)", res.get("mensal_noc") or 0, res.get("setup_noc") or 0))
    if c["tem_soc"]:
        linhas.append(("SOC, segurança e detecção (Wazuh)", res.get("mensal_soc") or 0, res.get("setup_soc") or 0))
    if (res.get("horas_mes") or 0) > 0:
        linhas.append(("Horas de especialista, por mês", res["horas_mes"], 0))
    ha = (res.get("composicao") or {}).get("ha")
    if ha and (ha.get("mensal") or 0) > 0:
        linhas.append(("HA, alta disponibilidade (SOC)", ha["mensal"], 0))
    r = 7
    for rotulo, mensal, setup in linhas:
        _valor(ws, f"A{r}", rotulo)
        _valor(ws, f"B{r}", mensal, FMT_BRL)
        _valor(ws, f"C{r}", setup, FMT_BRL)
        r += 1
    # As linhas vêm arredondadas em centavos. O total do sistema usa a mensalidade sem arredondar
    # ((valor total − setup) ÷ meses). A diferença vai numa linha própria, para o total bater com a planilha.
    meses_ = res.get("meses") or 0
    mensal_exato = ((res.get("tcv") or 0) - (res.get("setup") or 0)) / meses_ if meses_ else 0
    _valor(ws, f"A{r}", "Arredondamento em centavos (para o total bater com o sistema)")
    _valor(ws, f"B{r}", round(mensal_exato - sum(m for _, m, _ in linhas), 6), FMT_BRL)
    _valor(ws, f"C{r}", 0, FMT_BRL)
    r += 1
    total = r
    _valor(ws, f"A{total}", "Total mensal e setup")
    _f(ws, f"B{total}", f"=SUM(B7:B{total - 1})", FMT_BRL)
    _f(ws, f"C{total}", f"=SUM(C7:C{total - 1})", FMT_BRL)
    _total_linha(ws, total, 3)
    tcv = total + 1
    _valor(ws, f"A{tcv}", "Valor total do contrato (mensal × prazo + setup)", negrito=True)
    _f(ws, f"B{tcv}", f"=ROUND(B{total}*{prazo}+C{total},2)", FMT_BRL, negrito=True)
    _nota(ws, f"A{tcv + 1}", "Totais são fórmulas. O preço vem do cálculo do sistema e não muda ao editar o Excel.")

    a = tcv + 3
    _secao(ws, a, "Add-ons (cobrados à parte, fora da mensalidade e do setup)", "E")
    _cab(ws, a + 1, ["Add-on", "Situação"], ["left", "left"])
    r = a + 2
    addons = []
    for op, tem in (("noc", c["tem_noc"]), ("soc", c["tem_soc"])):
        if tem:
            for item in (res.get("escopo") or {}).get(op, {}).get("itens", []):
                if item[2] == "addon":
                    addons.append((item[1], _situacao(item)))
    if not addons:
        _valor(ws, f"A{r}", "Nenhum add-on disponível neste escopo.")
    for nome, situacao in addons:
        _valor(ws, f"A{r}", nome)
        _valor(ws, f"B{r}", situacao, alinhar="left")
        r += 1
    _tela(ws, {"A": 56, "B": 44, "C": 24, "D": 4, "E": 4})
    return {
        "total_mensal": f"'Composição de preço'!B{total}",
        "total_setup": f"'Composição de preço'!C{total}",
        "tcv": f"'Composição de preço'!B{tcv}",
    }


def _brl(v) -> str:
    """Mesmo formato da tela: R$ 1.234,56."""
    s = f"{float(v or 0):,.2f}"
    return "R$ " + s.replace(",", "X").replace(".", ",").replace("X", ".")


def _pct(v) -> str:
    return f"{float(v or 0):.2f}".rstrip("0").rstrip(".").replace(".", ",") + "%"


def _montagem(ws, c):
    """Passo a passo do preco: mesma ordem da tela e da impressao (preco por tier, volume, minimo, combo, prazo)."""
    res = c["res"]
    comp = res.get("composicao")
    _banda(ws, 1, "Como o preço é montado", "D")
    if not comp:
        _valor(ws, "A3", "Passo a passo do preço " + NAO_REGISTRADO)
        _tela(ws, {"A": 52, "B": 66, "C": 22, "D": 14})
        return
    _nota(ws, "A2", "Ordem: preço do tier por ativo, desconto por volume, ajuste de mínimo, desconto combo NOC + SOC e desconto por prazo.")
    meses = comp["total"]["meses"]
    r = 4

    def linha(passo, como, valor, negrito=False, fundo=None):
        nonlocal r
        _valor(ws, f"A{r}", passo, negrito=negrito, fundo=fundo)
        _valor(ws, f"B{r}", como, alinhar="left", fundo=fundo)
        if isinstance(valor, str):
            _valor(ws, f"C{r}", valor, alinhar="right", negrito=negrito, fundo=fundo)
        else:
            _valor(ws, f"C{r}", valor, FMT_BRL, negrito=negrito, fundo=fundo)
        r += 1
        return r - 1

    def servico(titulo, X, tipo):
        nonlocal r
        _secao(ws, r, f"{titulo} · {X.get('tier_nome') or X.get('tier', '')}", "D")
        r += 1
        _cab(ws, r, ["Passo", "Como é calculado", "Valor"], ["left", "left", "right"])
        r += 1
        n = 0

        def passo(nome):
            nonlocal n
            n += 1
            return f"{n}. {nome}"

        preco = lambda q, p: f"{int(q or 0):,}".replace(",", ".") + f" × {_brl(p)} (preço do {X.get('tier', '')})"
        if tipo == "noc":
            linha(passo("Servidores ou VMs"), preco(X["servidores"], X["preco_servidor"]), X["tab_servidores"])
            linha(passo("Equipamentos de rede"), preco(X["equipamentos"], X["preco_equipamento"]), X["tab_equipamentos"])
            if X.get("nao_conta"):
                linha("Não conta no preço", f"{int(X['nao_conta'])} itens monitorados, sem cobrança", "—")
        else:
            linha(passo("Estações de trabalho"), preco(X["estacoes"], X["preco_estacao"]), X["tab_estacoes"])
            linha(passo("Servidores"), preco(X["servidores"], X["preco_servidor"]), X["tab_servidores"])
            linha(passo("Dispositivos de rede (Syslog e API, sem agente)"), preco(X["fontes_log"], X["preco_fonte"]), X["tab_fontes"])
        linha("Valor de tabela", "soma dos itens acima, antes de qualquer desconto", X["tabela"], negrito=True, fundo=CINZA)
        linha(passo("Desconto por volume"),
              f"{_pct(X['desc_vol_pct'])} de desconto médio sobre {int(X['ativos'])} ativos. Cada faixa desconta só os ativos dela.",
              -X["desc_vol"] if X["desc_vol"] else "sem desconto")
        if X.get("ajuste_minimo", 0) > 0:
            linha(passo("Mínimo do tier"), f"o valor ficou abaixo do mínimo de {_brl(X['minimo'])} por mês, então sobe até esse mínimo", X["ajuste_minimo"])
        else:
            linha(passo("Mínimo do tier"), f"mínimo de {_brl(X['minimo'])} por mês. O valor já passou dele, então não sobe", "—")
        linha("Base após volume e mínimo", "valor de tabela − desconto por volume + ajuste de mínimo", X["base"], negrito=True, fundo=CINZA)
        if X.get("combo_pct", 0) > 0:
            linha(passo("Desconto combo NOC + SOC"), f"{_pct(X['combo_pct'])} por levar os dois serviços juntos", -X["combo"])
        linha(passo("Desconto por prazo"),
              f"{_pct(X['prazo_pct'])} por contrato de {meses} meses" + ("" if X["prazo_pct"] else " (sem desconto nesse prazo)"),
              -X["prazo"] if X["prazo"] else "—")
        linha(f"Mensalidade do {'NOC' if tipo == 'noc' else 'SOC'}", "base − combo − desconto por prazo", X["mensal"], negrito=True, fundo=CINZA)
        setup_txt = (f"{str(X['setup_fator']).replace('.', ',')} mensalidade(s) do serviço, no prazo de {meses} meses"
                     if X.get("setup_fator") else "sem setup neste prazo")
        linha(passo("Setup, pago uma vez"), setup_txt, X["setup"])
        r += 1

    if c["tem_noc"] and comp.get("noc"):
        servico("NOC · Zabbix", comp["noc"], "noc")
    if c["tem_soc"] and comp.get("soc"):
        servico("SOC · Wazuh", comp["soc"], "soc")

    ha = comp.get("ha")
    if ha:
        _secao(ws, r, "Alta disponibilidade (HA) · SOC", "D")
        r += 1
        _cab(ws, r, ["Parcela", "Como é calculado", "Valor"], ["left", "left", "right"])
        r += 1
        linha("Nós do indexer", f"{ha['nos']} nós no total: 1 principal e {ha['nos_extras']} extra(s)", f"{ha['nos']} nós")
        linha("Nós extras: vCPU", f"{ha['nos_extras']} nó(s) × {ha['vcpu_no']} vCPU por nó, convertidas em OCPU", ha["cpu_oci"])
        linha("Nós extras: memória", f"{ha['nos_extras']} nó(s) × {ha['ram_no']} GB por nó", ha["ram_oci"])
        linha("Cópia extra dos dados (disco)", f"+{ha['disco_rep_gb']} GB de réplica dos índices, pelo custo do disco", ha["disco_rep_oci"])
        linha("Disco de sistema dos nós extras", f"{ha['nos_extras']} nó(s) × {round(ha['disco_sis_gb'] / max(ha['nos_extras'], 1))} GB de sistema e pacotes, pelo custo do disco", ha["disco_sis_oci"])
        linha("Custo do HA na OCI, por mês", "soma das parcelas acima", ha["custo_oci"], negrito=True, fundo=CINZA)
        linha("Valor do HA cobrado, por mês",
              f"custo do HA × {str(ha['fator_preco']).replace('.', ',')}" + (" (repasse ao custo)" if ha["fator_preco"] == 1 else ""),
              ha["mensal"], negrito=True, fundo=CINZA)
        r += 1

    h = comp.get("horas") or {}
    if h.get("horas", 0) > 0:
        _secao(ws, r, "Horas de especialista", "D")
        r += 1
        linha("Horas por mês", f"{h['horas']} h por mês × {_brl(h['valor_hora'])} a hora", h["mensal"])
        r += 1

    t = comp["total"]
    _secao(ws, r, "Total da proposta", "D")
    r += 1
    _cab(ws, r, ["Item", "Como é calculado", "Valor"], ["left", "left", "right"])
    r += 1
    linha("Mensalidade dos serviços", "soma das mensalidades do NOC e do SOC", t["mensal_servicos"])
    if h.get("horas", 0) > 0:
        linha("Horas de especialista", "entram na mensalidade todo mês", h["mensal"])
    if ha:
        linha("Alta disponibilidade (HA), SOC", "custo dos nós extras e da cópia dos dados (bloco HA acima)", ha["mensal"])
    mensal = linha("Mensalidade total, por mês", "serviços + horas + HA", t["mensal"], negrito=True, fundo=CINZA)
    setup = linha("Setup, pago uma vez", "soma dos setups do NOC e do SOC", t["setup"])
    tcv = r
    _valor(ws, f"A{r}", "Valor total do contrato", negrito=True, fundo=CINZA)
    _valor(ws, f"B{r}", f"mensalidade total × {meses} meses + setup", alinhar="left", fundo=CINZA)
    _f(ws, f"C{r}", f"=ROUND(C{mensal}*{meses}+C{setup},2)", FMT_BRL, negrito=True, fundo=CINZA)
    r += 2

    _secao(ws, r, "Faixas de volume", "D")
    r += 1
    _cab(ws, r, ["Faixa de ativos", "Desconto", "NOC", "SOC"], ["left", "right", "center", "center"])
    r += 1
    n_noc = int(comp["noc"]["ativos"]) if comp.get("noc") else None
    n_soc = int(comp["soc"]["ativos"]) if comp.get("soc") else None
    for f in comp.get("faixas_volume", []):
        ini, fim = f["ini"], f["fim"]
        if fim is None:
            rot = f"acima de {ini - 1:,} ativos".replace(",", ".")
        elif ini == 1:
            rot = f"de 1 a {fim:,} ativos".replace(",", ".")
        else:
            rot = f"de {ini:,} a {fim:,} ativos".replace(",", ".")
        dentro = lambda x: x is not None and x >= ini and (fim is None or x <= fim)
        ativa = dentro(n_noc) or dentro(n_soc)
        fundo = AZUL if ativa else None
        _valor(ws, f"A{r}", rot, fundo=fundo)
        _valor(ws, f"B{r}", f["desc"] / 100, FMT_PCT, alinhar="right", fundo=fundo)
        _valor(ws, f"C{r}", f"← {n_noc} ativos aqui" if dentro(n_noc) else "", alinhar="center", fundo=fundo)
        _valor(ws, f"D{r}", f"← {n_soc} ativos aqui" if dentro(n_soc) else "", alinhar="center", fundo=fundo)
        r += 1
    _tela(ws, {"A": 52, "B": 66, "C": 22, "D": 16})


def _escopo_hosts(ws, c, interno):
    ultima = "H" if interno else "G"
    _banda(ws, 1, "Escopo de hosts e métricas", ultima)
    if not c["tem_noc"]:
        # Sem NOC contratado nao ha hosts a monitorar: a aba traz so as fontes do SOC.
        _nota(ws, "A3", "NOC não contratado nesta cotação. Esta aba traz apenas as fontes do SOC.")
        return _escopo_soc(ws, c, interno, 5, ultima, None)
    _valor(ws, "A3", "Intervalo de coleta (segundos)", negrito=True)
    _valor(ws, "B3", c["iv"], FMT_INT, alinhar="right")
    _nota(ws, "A4", "Métricas total = quantidade × métricas por item. NVPS = métricas total ÷ intervalo de coleta.")

    cab = ["Grupo de ativos", "Descrição", "Quantidade", "Complexidade", "Métricas por item", "Métricas total", "Classe de cobrança"]
    if interno:
        cab.append("NVPS total")
    alin = ["left", "left", "right", "center", "right", "right", "center", "right"][:len(cab)]
    _cab(ws, 6, cab, alin)
    ini = 7
    r = ini
    for g in c["grupos"]:
        _valor(ws, f"A{r}", g.get("grupo", ""))
        _valor(ws, f"B{r}", g.get("descricao", ""), alinhar="left")
        _valor(ws, f"C{r}", g.get("qtd", 0), FMT_INT)
        _valor(ws, f"D{r}", g.get("nivel", ""), alinhar="center")
        _valor(ws, f"E{r}", _metrica_item(c["par"], g.get("nivel", "")), FMT_INT)
        _f(ws, f"F{r}", f"=C{r}*E{r}", FMT_INT)
        _valor(ws, f"G{r}", CLASSES.get(g.get("classe"), "Não conta"), alinhar="center")
        if interno:
            _f(ws, f"H{r}", f"=F{r}/$B$3", FMT_NUM)
        r += 1
    fim = r - 1
    total = r
    _valor(ws, f"A{total}", "Total de itens monitorados")
    _f(ws, f"C{total}", f"=SUM(C{ini}:C{fim})", FMT_INT)
    _f(ws, f"F{total}", f"=SUM(F{ini}:F{fim})", FMT_INT)
    if interno:
        _f(ws, f"H{total}", f"=SUM(H{ini}:H{fim})", FMT_NUM)
    _total_linha(ws, total, 8 if interno else 7)

    # como os ativos entram no preco
    q = total + 2
    _secao(ws, q, "Como os ativos entram no preço", ultima)
    _cab(ws, q + 1, ["Classe de cobrança", "Quantidade"], ["left", "right"])
    k = q + 2
    linha_classe = {}
    for codigo in (0, 1, 2):
        nome = CLASSES[codigo]
        _valor(ws, f"A{k}", nome)
        _f(ws, f"B{k}", f'=SUMIF($G${ini}:$G${fim},"{nome}",$C${ini}:$C${fim})', FMT_INT)
        linha_classe[codigo] = k
        k += 1
    _nota(ws, f"A{k}", "Servidores/VMs e equipamentos de rede entram no preço do NOC. Itens 'não conta' são monitorados, mas não geram cobrança.")
    k += 2

    return _escopo_soc(ws, c, interno, k, ultima,
                       {"total_itens": f"'Escopo de hosts'!C{total}",
                        "total_metricas": f"'Escopo de hosts'!F{total}",
                        "total_nvps": f"'Escopo de hosts'!H{total}" if interno else None})


def _escopo_soc(ws, c, interno, k, ultima, refs_noc):
    refs_noc = refs_noc or {"total_itens": None, "total_metricas": None, "total_nvps": None}
    total_agentes = None
    if c["tem_soc"]:
        _secao(ws, k, "Fontes do SOC (endpoints Wazuh)", ultima)
        cab_w = ["Tipo de endpoint", "Agentes"]
        if interno:
            cab_w += ["Eventos por segundo", "GB em 90 dias"]
        _cab(ws, k + 1, cab_w, ["left"] + ["right"] * (len(cab_w) - 1))
        r = k + 2
        ini_w = r
        if not c["endpoints"]:
            _valor(ws, f"A{r}", "Nenhum endpoint Wazuh informado.")
            r += 1
        for e in c["endpoints"]:
            _valor(ws, f"A{r}", e.get("tipo", ""))
            _valor(ws, f"B{r}", e.get("agentes", 0), FMT_INT)
            if interno:
                eps = e.get("eps")
                gb = e.get("gb_90d")
                _valor(ws, f"C{r}", NAO_REGISTRADO if eps is None else eps, FMT_NUM, alinhar="right")
                _valor(ws, f"D{r}", NAO_REGISTRADO if gb is None else gb, FMT_NUM, alinhar="right")
            r += 1
        if c["endpoints"]:
            _valor(ws, f"A{r}", "Total de agentes")
            _f(ws, f"B{r}", f"=SUM(B{ini_w}:B{r - 1})", FMT_INT)
            _total_linha(ws, r, 4 if interno else 2)
            total_agentes = f"'Escopo de hosts'!B{r}"

    _tela(ws, {"A": 40, "B": 44 if not interno else 36, "C": 16, "D": 22, "E": 18, "F": 18, "G": 24, "H": 18})
    return {**refs_noc, "total_agentes": total_agentes}


def _atividades(ws, c):
    _banda(ws, 1, "Atividades por tier", "B")
    r = 3
    escopo = c["res"].get("escopo") or {}
    for op, titulo, tem in (("noc", "NOC", c["tem_noc"]), ("soc", "SOC", c["tem_soc"])):
        bloco = escopo.get(op)
        if not tem or not bloco:
            continue
        _secao(ws, r, f"{titulo} · {bloco.get('tier', '')}", "B")
        r += 1
        _cab(ws, r, ["Atividade", "Situação neste tier"], ["left", "left"])
        r += 1
        for tipo, rotulo in (("funcionalidade", "Funcionalidades"), ("suporte", "Suporte"), ("relatorio", "Relatórios")):
            itens = [i for i in bloco.get("itens", []) if i[0] == tipo]
            if not itens:
                continue
            _valor(ws, f"A{r}", rotulo, negrito=True)
            r += 1
            for item in itens:
                _valor(ws, f"A{r}", "   " + str(item[1]))
                _valor(ws, f"B{r}", _situacao(item), alinhar="left")
                r += 1
        r += 1
    _nota(ws, f"A{r}", "Add-ons são cobrados à parte e não estão incluídos na mensalidade nem no setup desta proposta.")
    _tela(ws, {"A": 60, "B": 46})


def _resumo(ws, c, p, pid, refs, interno):
    res = c["res"]
    servico = c["servico"]
    _banda(ws, 1, "Proposta comercial", "C")
    _valor(ws, "A2", f"{p['cliente'] or 'Cliente não informado'} · Monitoramento gerenciado NOC e SOC", cor=TXT_CINZA, tam=11)

    kpis = [("A", "Mensalidade, por mês", f"={refs['total_mensal']}"),
            ("B", "Setup, pago uma vez", f"={refs['total_setup']}"),
            ("C", "Valor total do contrato", f"={refs['tcv']}")]
    for col, rotulo, formula in kpis:
        _valor(ws, f"{col}4", rotulo, cor=TXT_CINZA, fundo=AZUL, alinhar="center")
        _f(ws, f"{col}5", formula, FMT_BRL, negrito=True, fundo=AZUL, tam=16, alinhar="center")
    ws.row_dimensions[5].height = 30

    _secao(ws, 7, "Ficha da proposta", "C")
    escopo = res.get("escopo") or {}
    ficha = [
        ("Cliente", p["cliente"] or "não informado", None),
        ("Serviços", SERV.get(servico, "—"), None),
        ("Prazo do contrato (meses)", res.get("meses") or 0, FMT_INT),
        ("Data da cotação", _data(p["criado_em"]), "dd/mm/yyyy"),
        ("Cotação nº", pid, None),
    ]
    if c["tem_noc"]:
        ficha.append(("Tier NOC", escopo.get("noc", {}).get("tier", "—"), None))
    if c["tem_soc"]:
        ficha.append(("Tier SOC", escopo.get("soc", {}).get("tier", "—"), None))
    r = 8
    for rotulo, valor, fmt in ficha:
        _valor(ws, f"A{r}", rotulo, negrito=True)
        _valor(ws, f"B{r}", valor, fmt, alinhar="left")
        r += 1

    r += 1
    _secao(ws, r, "Escopo em números", "C")
    r += 1
    numeros = []
    if c["tem_noc"]:
        numeros.append(("Itens monitorados (NOC)", f"={refs['total_itens']}", FMT_INT))
        numeros.append(("Métricas monitoradas", f"={refs['total_metricas']}", FMT_INT))
        if interno:
            numeros.append(("Volume NOC (NVPS)", f"={refs['total_nvps']}", FMT_NUM))
    if c["tem_soc"] and refs.get("total_agentes"):
        numeros.append(("Agentes Wazuh (SOC)", f"={refs['total_agentes']}", FMT_INT))
    if c["tem_soc"] and interno:
        eps = ((c["dim"] or {}).get("wazuh") or {}).get("eps")
        numeros.append(("Eventos por segundo (SOC)", eps, FMT_NUM))
    for rotulo, valor, fmt in numeros:
        _valor(ws, f"A{r}", rotulo)
        if isinstance(valor, str):
            _f(ws, f"B{r}", valor, fmt, alinhar="left")
        else:
            _valor(ws, f"B{r}", NAO_REGISTRADO if valor is None else valor, fmt, alinhar="left")
        r += 1

    r += 1
    _secao(ws, r, "Destaques", "C")
    r += 1
    destaques = []
    for op, tem, nome in (("noc", c["tem_noc"], "NOC"), ("soc", c["tem_soc"], "SOC")):
        if not tem:
            continue
        itens = escopo.get(op, {}).get("itens", [])
        incluidas = sum(1 for i in itens if i[2] not in ("nao", "addon"))
        addons = sum(1 for i in itens if i[2] == "addon")
        tier = escopo.get(op, {}).get("tier", "")
        destaques.append(f"{nome} no {tier}: {incluidas} atividades incluídas e {addons} add-ons disponíveis à parte.")
    grupos_com_ativos = sum(1 for g in c["grupos"] if (g.get("qtd") or 0) > 0)
    destaques.append(f"Itens distribuídos em {grupos_com_ativos} grupos de ativos (detalhe na aba Escopo de hosts).")
    for d in destaques:
        _valor(ws, f"A{r}", "• " + d)
        r += 1

    r += 1
    _secao(ws, r, "Premissas", "C")
    r += 1
    for t in [
        "Valores em reais (R$), com impostos inclusos.",
        "Add-ons são cobrados à parte e não entram na mensalidade nem no setup.",
        "Quantidades, métricas e totais são fórmulas. O preço não é recalculado no Excel: para mudar preço, refaça a cotação no sistema.",
    ]:
        _valor(ws, f"A{r}", "• " + t)
        r += 1
    _tela(ws, {"A": 44, "B": 26, "C": 26, "D": 6})


def _dimensionamento(ws, c):
    dim = c["dim"]
    _banda(ws, 1, "Dimensionamento de infraestrutura (uso interno)", "C")
    if not dim:
        _valor(ws, "A3", "Dimensionamento " + NAO_REGISTRADO)
        _tela(ws, {"A": 46, "B": 30, "C": 20})
        return
    z = dim.get("zabbix") or {}
    w = dim.get("wazuh") or {}
    o = dim.get("oci") or {}
    z_nao = "Não contratado nesta cotação" if not c["tem_noc"] else None
    w_nao = "Não contratado nesta cotação" if not c["tem_soc"] else None

    def bloco(titulo, linhas, r):
        _secao(ws, r, titulo, "C")
        r += 1
        for rotulo, valor, fmt in linhas:
            _valor(ws, f"A{r}", rotulo)
            _valor(ws, f"B{r}", NAO_REGISTRADO if valor is None else valor, fmt, alinhar="right")
            r += 1
        return r + 1

    if z_nao:
        _secao(ws, 3, "Zabbix (NOC)", "C")
        _valor(ws, "A4", z_nao)
        r = 6
    else:
        r = bloco("Zabbix (NOC)", [
        ("Faixa de hardware", z.get("tier"), None),
        ("Limite de métricas da faixa", z.get("limite_metricas"), FMT_INT),
        ("vCPU da faixa", z.get("vcpu"), FMT_NUM),
        ("Memória (GB)", z.get("ram_gb"), FMT_NUM),
        ("OCPU equivalentes na OCI", z.get("vcpu_oci"), FMT_NUM),
        ("Disco do histórico (GB)", z.get("disco_historico_gb"), FMT_NUM),
        ("Disco de tendências (GB)", z.get("disco_tendencia_gb"), FMT_NUM),
        ("Disco de eventos (GB)", z.get("disco_eventos_gb"), FMT_NUM),
        ("Disco total (GB)", z.get("disco_gb"), FMT_NUM),
        ("Backup, % do disco", None if z.get("backup_pct") is None else z["backup_pct"] / 100, FMT_PCT),
        ("Backup (GB)", z.get("backup_gb"), FMT_NUM),
        ("Proxies", z.get("proxies"), FMT_INT),
    ], 3)
    if w_nao:
        _secao(ws, r, "Wazuh (SOC)", "C")
        _valor(ws, f"A{r + 1}", w_nao)
        r += 3
    else:
        r = bloco("Wazuh (SOC)", [
        ("Modo de dimensionamento", None if not w else ("Mínimo (até o limite de ativos)" if w.get("modo") == "minimo" else "Recomendado"), None),
        ("Estações de trabalho", w.get("estacoes"), FMT_INT),
        ("Servidores", w.get("servidores"), FMT_INT),
        ("Fontes de log sem agente", w.get("fontes_log"), FMT_INT),
        ("Eventos por segundo", w.get("eps"), FMT_NUM),
        ("vCPU", w.get("vcpu"), FMT_NUM),
        ("Memória (GB)", w.get("ram_gb"), FMT_NUM),
        ("Dados do indexer (GB)", w.get("dados_indexer_gb"), FMT_NUM),
        ("Categorias no indexer", w.get("categorias_indexer"), FMT_INT),
        ("GB por categoria", w.get("gb_categoria"), FMT_NUM),
        ("GB de CTI", w.get("gb_cti"), FMT_NUM),
        ("GB de sistema e pacotes (fixo)", w.get("gb_sistema"), FMT_NUM),
        ("Fator do disco (dados × fator + sistema)", w.get("fator_disco"), FMT_NUM),
        ("Disco (GB)", w.get("disco_gb"), FMT_NUM),
        ("Valor do HA cobrado, por mês", w.get("ha_mensal"), FMT_BRL),
        ("Arquivo de logs (GB)", w.get("arquivo_gb"), FMT_NUM),
        ("Meses de arquivo", w.get("archive_meses"), FMT_INT),
        ("Réplicas do indexador", w.get("replicas"), FMT_INT),
    ], r)
    bloco("Preços OCI usados (R$)", [
        ("OCPU, por mês", o.get("ocpu"), FMT_BRL),
        ("Memória, por GB ao mês", o.get("ram_gb"), FMT_BRL),
        ("Bloco, por GB ao mês", o.get("bloco_gb"), '"R$" 0.0000'),
        ("Archive, por GB ao mês", o.get("archive_gb"), '"R$" 0.0000'),
    ], r)
    _tela(ws, {"A": 46, "B": 30, "C": 20})


def _custo(ws, c):
    res = c["res"]
    dim = c["dim"] or {}
    par = c["par"]
    z = (dim.get("zabbix") or {}).get("custos") or {}
    w = (dim.get("wazuh") or {}).get("custos") or {}
    _banda(ws, 1, "Custo e margem (uso interno)", "D")
    _cab(ws, 3, ["Componente (mensal)", "NOC", "SOC", "Total"])
    linhas = [
        ("vCPU (OCI)", z.get("cpu"), w.get("cpu")),
        ("Memória (OCI)", z.get("ram"), w.get("ram")),
        ("Disco (OCI)", z.get("disco"), w.get("disco")),
        ("Backup e arquivo (OCI)", z.get("backup"), w.get("archive")),
    ]
    r = 4
    for rotulo, noc, soc in linhas:
        _valor(ws, f"A{r}", rotulo)
        _valor(ws, f"B{r}", noc or 0, FMT_BRL)
        _valor(ws, f"C{r}", soc or 0, FMT_BRL)
        _f(ws, f"D{r}", f"=B{r}+C{r}", FMT_BRL)
        r += 1
    infra = r
    _valor(ws, f"A{infra}", "Subtotal de infraestrutura")
    for col in "BCD":
        _f(ws, f"{col}{infra}", f"=SUM({col}4:{col}{infra - 1})", FMT_BRL)
    _total_linha(ws, infra, 4)

    time_ = infra + 1
    _valor(ws, f"A{time_}", "Equipe compartilhada (time)")
    _valor(ws, f"B{time_}", res.get("time_noc") or 0, FMT_BRL)
    _valor(ws, f"C{time_}", res.get("time_soc") or 0, FMT_BRL)
    _f(ws, f"D{time_}", f"=B{time_}+C{time_}", FMT_BRL)

    horas = time_ + 1
    _valor(ws, f"A{horas}", "Horas de especialista (horas × custo por hora)")
    _valor(ws, f"D{horas}", (res.get("horas_h") or 0) * (par.get("ch") or 0), FMT_BRL)

    custo = horas + 1
    _valor(ws, f"A{custo}", "Custo mensal total", negrito=True)
    _f(ws, f"B{custo}", f"=B{infra}+B{time_}", FMT_BRL, negrito=True)
    _f(ws, f"C{custo}", f"=C{infra}+C{time_}", FMT_BRL, negrito=True)
    _f(ws, f"D{custo}", f"=D{infra}+D{time_}+D{horas}", FMT_BRL, negrito=True)
    _total_linha(ws, custo, 4)

    r = custo + 2
    _secao(ws, r, "Receita e margem", "D")
    r += 1
    for rotulo, valor in [
        ("Mensalidade (valor do sistema)", res.get("mensalidade") or 0),
        ("Piso de negociação (valor do sistema)", res.get("piso") or 0),
        ("Descontos aplicados, total", res.get("desc_total_brl") or 0),
        ("Valor total do contrato (valor do sistema)", res.get("tcv") or 0),
    ]:
        _valor(ws, f"A{r}", rotulo)
        _valor(ws, f"D{r}", valor, FMT_BRL)
        r += 1
    margem = res.get("margem")
    _valor(ws, f"A{r}", "Margem sobre a receita líquida (valor do sistema)", negrito=True)
    _valor(ws, f"D{r}", None if margem is None else margem / 100, FMT_PCT, negrito=True)
    r += 1
    _valor(ws, f"A{r}", "Alerta de margem mínima (parâmetro)")
    _valor(ws, f"D{r}", (par.get("margemin") or 0) / 100, FMT_PCT)
    r += 2
    _nota(ws, f"A{r}", "Custo e margem vêm do cálculo do sistema no momento da cotação. Margem abaixo do alerta pede revisão de preço, time ou infraestrutura.")
    _tela(ws, {"A": 54, "B": 20, "C": 20, "D": 22})


def _parametros(ws, par):
    _banda(ws, 1, "Parâmetros usados na cotação", "B")
    _cab(ws, 3, ["Chave", "Valor"])
    r = 4
    for chave in sorted(par):
        _valor(ws, f"A{r}", chave)
        _valor(ws, f"B{r}", par[chave], "General", alinhar="right")
        r += 1
    _tela(ws, {"A": 30, "B": 22})


def gerar_xlsx(p: dict, pid: int, modo: str) -> bytes:
    """p: linha da tabela propostas (cliente, servico, criado_em, entrada, resultado, parametros)."""
    if modo not in MODOS:
        raise ValueError("modo invalido")
    interno = modo == "interno"
    res = json.loads(p["resultado"] or "{}")
    ent = json.loads(p["entrada"] or "{}")
    par = json.loads(p.get("parametros") or "{}")
    c = _contexto(p, res, ent, par, res.get("dimensionamento"))

    wb = Workbook()
    ws_resumo = wb.active
    ws_resumo.title = "Resumo"
    ws_comp = wb.create_sheet("Composição de preço")
    ws_mont = wb.create_sheet("Como o preço é montado")
    ws_hosts = wb.create_sheet("Escopo de hosts")
    ws_ativ = wb.create_sheet("Atividades")

    refs = {}
    refs.update(_composicao(ws_comp, c, p, pid))
    _montagem(ws_mont, c)
    refs.update(_escopo_hosts(ws_hosts, c, interno))
    _atividades(ws_ativ, c)
    _resumo(ws_resumo, c, p, pid, refs, interno)
    if interno:
        _dimensionamento(wb.create_sheet("Dimensionamento"), c)
        _custo(wb.create_sheet("Custo e margem"), c)
        _parametros(wb.create_sheet("Parâmetros"), par)

    saida = io.BytesIO()
    wb.save(saida)
    return saida.getvalue()
