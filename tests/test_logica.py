"""Regras de negocio do backend: o que entra, o que e recusado, o que e gravado."""
import json
import math

import pytest

from app import validacao as v
from app.erros import ErroHttp


def _recusa(fn, *args, status=400):
    with pytest.raises(ErroHttp) as e:
        fn(*args)
    assert e.value.status == status
    return e.value


# ---------- parametros ----------
ATUAIS = {"split": 50.0, "occ": 85.0}


def test_parametro_sem_mudanca_nao_gera_registro():
    assert v.parametros_para_gravar([{"chave": "split", "valor": 50}], ATUAIS) == []


def test_parametro_com_mudanca_gera_anterior_e_novo():
    assert v.parametros_para_gravar([{"chave": "split", "valor": 40}], ATUAIS) == [("split", 50.0, 40.0)]


def test_parametro_aceita_zero_e_limite_superior():
    r = v.parametros_para_gravar([{"chave": "split", "valor": 0}, {"chave": "occ", "valor": 1e12}], ATUAIS)
    assert [x[2] for x in r] == [0.0, 1e12]


@pytest.mark.parametrize("valor", [True, False, "40", None, [40], -1, 1e12 + 1, math.nan, math.inf, -math.inf])
def test_parametro_valor_invalido_recusado(valor):
    _recusa(v.parametros_para_gravar, [{"chave": "split", "valor": valor}], ATUAIS)


def test_parametro_chave_desconhecida_recusada():
    _recusa(v.parametros_para_gravar, [{"chave": "nao_existe", "valor": 1}], ATUAIS)


@pytest.mark.parametrize("chave", [None, 123, ["split"], {"a": 1}])
def test_parametro_chave_nao_texto_recusada(chave):
    _recusa(v.parametros_para_gravar, [{"chave": chave, "valor": 1}], ATUAIS)


def test_lista_de_parametros_formato_e_tamanho():
    _recusa(v.parametros_para_gravar, {"chave": "split", "valor": 1}, ATUAIS)
    _recusa(v.parametros_para_gravar, ["texto"], ATUAIS)
    _recusa(v.parametros_para_gravar, [{"chave": "split", "valor": 1}] * 201, ATUAIS)


# ---------- id de proposta ----------
@pytest.mark.parametrize("valor", ["1", "42", "999999999999"])
def test_id_valido(valor):
    assert v.id_proposta(valor) == int(valor)


@pytest.mark.parametrize("valor", ["0", "-1", "1.5", "abc", "", "1e3", "1 OR 1=1", "9" * 13, " 1"])
def test_id_invalido_recusado(valor):
    _recusa(v.id_proposta, valor)


# ---------- proposta ----------
def test_proposta_campos_basicos():
    cliente, servico, entrada, parametros, resultado = v.proposta_campos(
        {"cliente": "  Unimed  ", "servico": "soc", "entrada": {"a": 1}, "parametros": {}, "resultado": {"m": 2}})
    assert cliente == "Unimed" and servico == "soc"
    assert json.loads(entrada) == {"a": 1} and json.loads(resultado) == {"m": 2}


def test_proposta_servico_invalido_vira_ambos():
    assert v.proposta_campos({"cliente": "x", "servico": "outro"})[1] == "both"


def test_proposta_cliente_vazio_recusado():
    _recusa(v.proposta_campos, {"cliente": "   "})
    _recusa(v.proposta_campos, {"cliente": 123})
    _recusa(v.proposta_campos, {})


def test_proposta_cliente_cortado_em_200():
    assert len(v.proposta_campos({"cliente": "a" * 500})[0]) == 200


def test_proposta_campo_json_que_nao_e_objeto_vira_vazio():
    assert v.proposta_campos({"cliente": "x", "entrada": ["lista"]})[2] == "{}"


def test_proposta_campo_json_grande_recusado():
    _recusa(v.proposta_campos, {"cliente": "x", "resultado": {"t": "a" * 200_000}}, status=413)


def test_proposta_corpo_nao_objeto_recusado():
    _recusa(v.proposta_campos, ["x"])


# ---------- tabelas ----------
# Cada linha: nome, descricao, quantidade, complexidade (0..3), classe no preco (0 servidor, 1 rede, 2 nao conta)
INVENTARIO_OK = [["Links", "", 31, 0, 1], ["Firewalls", "desc", 16, 2, 1], ["Wi-Fi", "", 150, 0, 2], ["IoT", "", 123, 3, 2]]


def test_tabela_inventario_valida_passa():
    assert json.loads(v.tabela_para_gravar("inventario", INVENTARIO_OK)) == INVENTARIO_OK


@pytest.mark.parametrize("linha", [
    ["Links", "", 31, 4, 1],       # complexidade fora de 0..3
    ["Links", "", -1, 0, 1],       # quantidade negativa
    ["Links", "", 100001, 0, 1],   # quantidade acima do limite
    ["", "", 1, 0, 1],             # nome vazio
    ["Links", "", "31", 0, 1],     # quantidade como texto
    ["Links", "", 1, 0],           # campos a menos (formato antigo, sem classe)
    ["Links", "x" * 201, 1, 0, 1], # descricao longa
    ["Links", "", 1, 0, 3],        # classe no preco fora de 0..2
])
def test_tabela_inventario_linha_invalida(linha):
    _recusa(v.tabela_para_gravar, "inventario", [linha])


def test_tabela_sem_linhas_ou_com_demais():
    _recusa(v.tabela_para_gravar, "inventario", [])
    _recusa(v.tabela_para_gravar, "inventario", [["a", "", 1, 0]] * 51)
    _recusa(v.tabela_para_gravar, "inventario", "texto")


def test_tabela_desconhecida_404():
    _recusa(v.tabela_para_gravar, "tabela_falsa", [[1]], status=404)


def test_zabbix_hw_precisa_de_limites_crescentes():
    ok = [[1000, "S", 2, 8], [10000, "M", 4, 16]]
    assert v.tabela_para_gravar("zabbix_hw", ok)
    _recusa(v.tabela_para_gravar, "zabbix_hw", [[10000, "M", 4, 16], [1000, "S", 2, 8]])
    _recusa(v.tabela_para_gravar, "zabbix_hw", [[1000, "S", 2, 8], [1000, "S2", 2, 8]])  # igual nao vale


def test_wazuh_e_zabbix_cloud_validam_tipos():
    _recusa(v.tabela_para_gravar, "wazuh_endpoints", [["Windows", 45, 0.5, 2]])  # falta a categoria
    assert v.tabela_para_gravar("wazuh_endpoints", [["Windows", 45, 0.5, 2, "sistema"]])
    _recusa(v.tabela_para_gravar, "wazuh_endpoints", [["Windows", True, 0.5, 2, "sistema"]])  # bool nao e numero
    assert v.tabela_para_gravar("zabbix_cloud", [[50, "Nano", 10]])
    _recusa(v.tabela_para_gravar, "zabbix_cloud", [[50, "Nano", -10]])


# ---------- rotas: regra de negocio ----------
def test_gravar_parametro_igual_nao_audita(cliente, banco):
    cliente.put("/api/parametros", data=json.dumps([{"chave": "split", "valor": 50}]),
                content_type="application/json")
    assert banco.auditoria == []


def test_gravar_parametro_mudanca_audita_com_usuario_do_cabecalho(cliente, banco):
    r = cliente.put("/api/parametros", data=json.dumps([{"chave": "split", "valor": 30}]),
                    content_type="application/json")
    assert r.get_json() == {"alterados": 1}
    assert banco.auditoria == [("split", 50.0, 30.0, "walker@infrati.com.br")]


def test_criar_proposta_grava_resultado_e_devolve_id(cliente, banco):
    r = cliente.post("/api/propostas", data=json.dumps({"cliente": "Acme", "servico": "noc",
                                                        "resultado": {"mensalidade": 10}}),
                     content_type="application/json")
    assert r.status_code == 200 and r.get_json()["id"] == 8
    assert banco.propostas[-1]["criado_por"] == "walker@infrati.com.br"

