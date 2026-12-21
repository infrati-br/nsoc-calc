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
    assert wb.sheetnames == ["Resumo", "Composição de preço", "Escopo de hosts", "Atividades"]
    textos = " ".join(str(c.value) for _, c in _todas_as_celulas(wb) if c.value is not None)
    assert "Margem" not in textos and "Custo" not in textos
    assert "Parâmetros" not in textos and "Dimensionamento" not in textos
    assert "Servidores Windows" not in textos  # o escopo de hosts aparece, mas os grupos de teste nao


def test_interno_traz_dimensionamento_custo_margem_e_parametros():
    wb = _abrir(exportacao.gerar_xlsx(_linha(), 5, "interno"))
    assert wb.sheetnames == ["Resumo", "Composição de preço", "Escopo de hosts", "Atividades",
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
    assert openpyxl.load_workbook(io.BytesIO(r.data)).sheetnames == ["Resumo", "Composição de preço", "Escopo de hosts", "Atividades"]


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
