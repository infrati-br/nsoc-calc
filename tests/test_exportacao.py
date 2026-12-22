"""Exportacao de proposta para Excel: conteudo por modo e protecao contra formula vinda do usuario."""
import io
import json


import openpyxl

from app import exportacao

RESULTADO = {
    "meses": 36, "mensalidade": 1350.0, "setup": 0.0, "tcv": 48600.0,
    "mensal_noc": 1350.0, "mensal_soc": 0.0, "horas_mes": 0.0,
    "setup_noc": 0.0, "setup_soc": 0.0, "dispositivos": 120, "metricas": 4000,
    "nvps": 12.5, "eps": 3.2, "faixa_zabbix": "Pequena",
    "infra_noc": 300.0, "infra_soc": 0.0, "time_noc": 86.5, "time_soc": 0.0,
    "desc_noc_brl": 100.0, "desc_soc_brl": 0.0, "desc_total_brl": 100.0,
    "margem": 62.41,
    "escopo": {
        "noc": {"tier": "Tier 1", "itens": [
            ["funcionalidade", "Templates", "incluso", "Incluso", 0],
            ["funcionalidade", "APM", "addon", "", 0],
        ]},
        "soc": {"tier": "", "itens": []},
        "horas": {"noc": 0, "soc": 0, "tier_noc": 1, "tier_soc": 1},
    },
}
ENTRADA = {
    "dispositivos": [{"grupo": "Servidores", "qtd": 10, "nivel": "Simples", "classe": 0}],
    "agentes": [{"tipo": "Estações de trabalho", "agentes": 5}],
}


def _linha(cliente="Unimed", servico="noc", resultado=RESULTADO, entrada=ENTRADA):
    return {
        "cliente": cliente, "servico": servico, "criado_em": "2026-12-18 16:16:24",
        "entrada": json.dumps(entrada), "resultado": json.dumps(resultado),
        "parametros": json.dumps({"cn": 1036.23, "margemin": 20}),
    }


def _abrir(bytes_):
    return openpyxl.load_workbook(io.BytesIO(bytes_))


def _todas_as_celulas(wb):
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                yield ws.title, c


def test_cliente_nao_traz_custo_margem_nem_parametros():
    wb = _abrir(exportacao.gerar_xlsx(_linha(), 5, "cliente"))
    assert wb.sheetnames == ["Resumo", "Composição de preço", "Como o preço é montado", "Escopo de hosts", "Atividades"]
    textos = " ".join(str(c.value) for _, c in _todas_as_celulas(wb) if c.value is not None)
    assert "Margem" not in textos and "Custo" not in textos
    assert "Parâmetros" not in textos and "Dimensionamento" not in textos
    assert "Servidores Windows" not in textos  # o escopo de hosts aparece, mas os grupos de teste nao


def test_interno_traz_dimensionamento_custo_margem_e_parametros():
    wb = _abrir(exportacao.gerar_xlsx(_linha(), 5, "interno"))
    assert wb.sheetnames == ["Resumo", "Composição de preço", "Como o preço é montado", "Escopo de hosts", "Atividades",
                             "Dimensionamento", "Custo e margem", "Parâmetros"]
    custo = wb["Custo e margem"]
    assert custo["B11"].value == "=B8+B9"  # custo total = infraestrutura + time, como formula
    margem = [c.value for row in custo.iter_rows() for c in row if c.value == 0.6241]
    assert margem, "margem do sistema (62,41%) deve estar gravada como 0,6241"


def test_totais_sao_formulas_editaveis():
    wb = _abrir(exportacao.gerar_xlsx(_linha(), 5, "cliente"))
    ws = wb["Resumo"]
    formulas = [c.value for _, c in _todas_as_celulas(wb) if isinstance(c.value, str) and c.value.startswith("=")]
    assert any(f.startswith("=SUM(") for f in formulas)
    assert any(f.startswith("=ROUND(") for f in formulas), "valor total deve ser formula"


def test_texto_do_cliente_com_formula_nao_executa():
    perigoso = '=HYPERLINK("http://x","clique")'
    wb = _abrir(exportacao.gerar_xlsx(_linha(cliente=perigoso), 5, "cliente"))
    achadas = [c for _, c in _todas_as_celulas(wb) if c.value == perigoso]
    assert achadas, "o nome do cliente deve aparecer como texto"
    assert all(c.data_type == "s" for c in achadas)  # texto, nunca formula


def test_proposta_sem_dimensionamento_marca_os_trechos():
    wb = _abrir(exportacao.gerar_xlsx(_linha(), 5, "interno"))
    textos = " ".join(str(c.value) for c in wb["Dimensionamento"]["A"] + wb["Dimensionamento"]["B"] if c.value)
    assert exportacao.NAO_REGISTRADO in textos or "não registrado" in textos


def test_dimensionamento_salvo_aparece_no_interno():
    res = dict(RESULTADO)
    res["dimensionamento"] = {
        "intervalo_s": 60,
        "grupos": [{"grupo": "Servidores Linux", "descricao": "VMs e fisicos", "qtd": 10,
                    "nivel": "Médio", "classe": 0}],
        "zabbix": {"tier": "Pequena", "limite_metricas": 4000, "vcpu": 2, "ram_gb": 8,
                   "vcpu_oci": 1, "disco_gb": 12.5, "backup_gb": 3, "proxies": 1,
                   "custos": {"cpu": 100, "ram": 50, "disco": 20, "backup": 5, "total": 175}},
        "wazuh": {"modo": "minimo", "estacoes": 0, "servidores": 10, "fontes_log": 0, "ativos": 10,
                  "eps": 1.2, "vcpu": 4, "ram_gb": 16, "disco_gb": 80, "arquivo_gb": 40,
                  "replicas": 1, "archive_meses": 12,
                  "endpoints": [{"tipo": "Servidores", "agentes": 10, "eps": 1.2, "gb_90d": 9.5}],
                  "custos": {"cpu": 10, "ram": 5, "disco": 2, "archive": 1, "total": 18}},
        "oci": {"ocpu": 95.5, "ram_gb": 5.7, "bloco_gb": 0.22, "archive_gb": 0.013},
    }
    wb = _abrir(exportacao.gerar_xlsx(_linha(servico="both", resultado=res), 5, "interno"))
    valores = [c.value for _, c in _todas_as_celulas(wb)]
    assert "Pequena" in valores and "Servidores Linux" in valores
    assert "Mínimo (até o limite de ativos)" in valores
    hosts = wb["Escopo de hosts"]
    assert any(c.value == "=C7*E7" for row in hosts.iter_rows() for c in row)  # metricas total por formula


def test_nome_do_arquivo_sem_caracteres_perigosos():
    nome = exportacao.nome_arquivo(9, 'Acme "Ltda" & Cia/ção', "interno")
    assert nome == "Proposta_9_acme-ltda-cia-cao_interno.xlsx"
    assert all(ch.isalnum() or ch in "_-." for ch in nome)


def test_modo_invalido_recusado():
    try:
        exportacao.gerar_xlsx(_linha(), 5, "outro")
    except ValueError:
        return
    raise AssertionError("modo invalido deveria ser recusado")


# ---------- Rotas ----------
def _proposta_completa(banco):
    banco.propostas[0].update({
        "cliente": "Teste", "servico": "noc", "criado_em": "2026-01-01 10:00:00",
        "entrada": "{}", "resultado": json.dumps(RESULTADO), "parametros": "{}",
    })


def test_rota_xlsx_devolve_planilha_com_nome_seguro(cliente, banco):
    _proposta_completa(banco)
    r = cliente.get("/api/propostas/7/xlsx")
    assert r.status_code == 200
    assert r.mimetype == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert 'filename="Proposta_7_teste_cliente.xlsx"' in r.headers["Content-Disposition"]
    assert openpyxl.load_workbook(io.BytesIO(r.data)).sheetnames == ["Resumo", "Composição de preço", "Como o preço é montado", "Escopo de hosts", "Atividades"]


def test_rota_xlsx_modo_interno_e_recusas(cliente, banco):
    _proposta_completa(banco)
    assert cliente.get("/api/propostas/7/xlsx?modo=interno").status_code == 200
    assert cliente.get("/api/propostas/7/xlsx?modo=outro").status_code == 400
    assert cliente.get("/api/propostas/999/xlsx").status_code == 404
    assert cliente.get("/api/propostas/abc/xlsx").status_code == 400


def test_pagina_de_propostas_e_menu(cliente):
    r = cliente.get("/propostas")
    assert r.status_code == 200
    assert "Propostas salvas" in r.get_data(as_text=True)
    assert "Propostas" in cliente.get("/tiers").get_data(as_text=True)


def test_servico_nao_contratado_e_diferente_de_dado_ausente():
    res = dict(RESULTADO)
    res["dimensionamento"] = {"grupos": [], "zabbix": None, "wazuh": None, "oci": {}}
    wb = _abrir(exportacao.gerar_xlsx(_linha(servico="soc", resultado=res), 5, "interno"))
    textos = [str(c.value) for row in wb["Dimensionamento"].iter_rows() for c in row if c.value]
    assert any("Não contratado" in t for t in textos)  # NOC nao contratado: so esse texto
    assert any(exportacao.NAO_REGISTRADO in t for t in textos)  # SOC contratado sem bloco salvo


# ---------- composicao do preco (passo a passo) e HA ----------
COMPOSICAO_NOC = {
    "tier": "Tier 1", "tier_nome": "Simples", "ativos": 10, "servidores": 10, "equipamentos": 0, "nao_conta": 0,
    "preco_servidor": 100.0, "preco_equipamento": 50.0, "tab_servidores": 1000.0, "tab_equipamentos": 0.0,
    "tabela": 1000.0, "desc_vol_pct": 0.0, "desc_vol": 0.0, "minimo": 1500.0, "ajuste_minimo": 500.0, "base": 1500.0,
    "combo_pct": 0.0, "combo": 0.0, "prazo_meses": 36, "prazo_pct": 10.0, "prazo": 150.0, "mensal": 1350.0,
    "setup_fator": 0, "setup": 0.0,
}
COMPOSICAO_SOC = {
    "tier": "Tier 2", "tier_nome": "Médio", "ativos": 20, "estacoes": 15, "servidores": 3, "fontes_log": 2,
    "preco_estacao": 20.0, "preco_servidor": 60.0, "preco_fonte": 40.0, "tab_estacoes": 300.0, "tab_servidores": 180.0,
    "tab_fontes": 80.0, "tabela": 560.0, "desc_vol_pct": 0.0, "desc_vol": 0.0, "minimo": 0.0, "ajuste_minimo": 0.0,
    "base": 560.0, "combo_pct": 0.0, "combo": 0.0, "prazo_meses": 36, "prazo_pct": 10.0, "prazo": 56.0, "mensal": 504.0,
    "setup_fator": 0, "setup": 0.0,
}
FAIXAS = [{"ini": 1, "fim": 100, "desc": 0}, {"ini": 101, "fim": 250, "desc": 10},
          {"ini": 251, "fim": 500, "desc": 20}, {"ini": 501, "fim": 1000, "desc": 30},
          {"ini": 1001, "fim": None, "desc": 40}]
HA = {"nos": 2, "nos_extras": 1, "fator_replica": 2, "vcpu_no": 8, "ram_no": 16, "cpu_oci": 120.0, "ram_oci": 60.0,
      "disco_rep_gb": 40.0, "disco_rep_oci": 4.0, "disco_sis_gb": 50.0, "disco_sis_oci": 5.0,
      "custo_oci": 189.0, "fator_preco": 1, "mensal": 189.0}
COMPOSICAO = {
    "versao": 1, "faixas_volume": FAIXAS, "noc": COMPOSICAO_NOC, "soc": COMPOSICAO_SOC, "ha": HA,
    "horas": {"horas": 0, "valor_hora": 210, "mensal": 0},
    "total": {"mensal_servicos": 1854.0, "mensal": 2038.0, "setup": 0.0, "meses": 36, "tcv": 73368.0,
              "desc_vend_pct": 5, "piso": 1936.1},
}


def _todos_os_textos(wb):
    return [str(c.value) for _, c in _todas_as_celulas(wb) if c.value is not None]


def _aba(wb, nome):
    return wb[nome]


def test_passo_a_passo_mostra_tabela_minimo_prazo_e_formula_do_contrato():
    res = {**RESULTADO, "composicao": COMPOSICAO}
    wb = _abrir(exportacao.gerar_xlsx(_linha(resultado=res, servico="noc"), 5, "cliente"))
    textos = _todos_os_textos(wb)
    assert any("sobe até esse mínimo" in t for t in textos)
    assert any("Desconto por prazo" in t for t in textos)
    formulas = [c.value for c in _aba(wb, "Como o preço é montado")["C"] if isinstance(c.value, str) and c.value.startswith("=")]
    assert any(f.startswith("=ROUND(") and "*36+" in f for f in formulas)


def test_ha_aparece_em_linha_propria_e_entra_no_total():
    res = {**RESULTADO, "composicao": COMPOSICAO}
    wb = _abrir(exportacao.gerar_xlsx(_linha(resultado=res, servico="both"), 5, "interno"))
    aba = _aba(wb, "Como o preço é montado")
    rotulos = {aba[f"A{r}"].value: aba[f"C{r}"].value for r in range(1, aba.max_row + 1)}
    assert rotulos["Nós extras: vCPU"] == 120.0
    assert rotulos["Nós extras: memória"] == 60.0
    assert rotulos["Cópia extra dos dados (disco)"] == 4.0
    assert rotulos["Disco de sistema dos nós extras"] == 5.0
    assert rotulos["Custo do HA na OCI, por mês"] == 189.0
    assert rotulos["Valor do HA cobrado, por mês"] == 189.0
    assert rotulos["Alta disponibilidade (HA), SOC"] == 189.0


def test_ha_sem_nos_extras_nao_aparece():
    comp = {**COMPOSICAO, "ha": None}
    res = {**RESULTADO, "composicao": comp}
    wb = _abrir(exportacao.gerar_xlsx(_linha(resultado=res, servico="both"), 5, "cliente"))
    assert not any("Alta disponibilidade" in t for t in _todos_os_textos(wb))


def test_proposta_antiga_sem_composicao_avisa_em_vez_de_inventar():
    wb = _abrir(exportacao.gerar_xlsx(_linha(), 5, "interno"))
    textos = _todos_os_textos(wb)
    assert any("Passo a passo do preço" in t and "reabra e salve de novo" in t for t in textos)
