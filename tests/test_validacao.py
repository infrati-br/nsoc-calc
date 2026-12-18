import pytest

from app import validacao as v
from app.erros import ErroHttp


def test_id_valido_e_invalido():
    assert v.id_proposta("12") == 12
    for ruim in ["0", "abc", "1.5", "-3", "", "9999999999999"]:
        with pytest.raises(ErroHttp) as e:
            v.id_proposta(ruim)
        assert e.value.status == 400


def test_parametros_chave_desconhecida_recusada():
    with pytest.raises(ErroHttp) as e:
        v.parametros_para_gravar([{"chave": "constructor", "valor": 1}], {"split": 50.0})
    assert e.value.status == 400


def test_parametros_valores_invalidos():
    atuais = {"split": 50.0}
    for valor in [-1, "50", None, True, float("nan"), 1e13]:
        with pytest.raises(ErroHttp):
            v.parametros_para_gravar([{"chave": "split", "valor": valor}], atuais)


def test_parametros_so_grava_mudanca_real():
    mudancas = v.parametros_para_gravar(
        [{"chave": "split", "valor": 50}, {"chave": "split", "valor": 40}], {"split": 50.0}
    )
    assert mudancas == [("split", 50.0, 40.0)]


def test_parametros_lista_grande_e_formato():
    with pytest.raises(ErroHttp):
        v.parametros_para_gravar({"chave": "split"}, {"split": 1.0})
    with pytest.raises(ErroHttp):
        v.parametros_para_gravar([{"chave": "split", "valor": 1}] * 201, {"split": 0.0})


def test_proposta_exige_cliente_e_normaliza_servico():
    with pytest.raises(ErroHttp):
        v.proposta_campos({"servico": "noc"})
    cliente, servico, *_ = v.proposta_campos({"cliente": "  Unimed  ", "servico": "xyz"})
    assert cliente == "Unimed" and servico == "both"


def test_proposta_campo_grande_recusado():
    with pytest.raises(ErroHttp) as e:
        v.proposta_campos({"cliente": "a", "entrada": {"x": "y" * 200000}})
    assert e.value.status == 413
