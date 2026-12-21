"""Regras de entrada. Funcoes puras, sem acesso ao banco nem a rede."""
import json
import math
import re

from .erros import ErroHttp

SERVICOS = {"both", "noc", "soc"}
LIMITE_CORPO = 262144
LIMITE_CAMPO_JSON = 100_000
LIMITE_LISTA = 200
_RE_CHAVE = re.compile(r"^[a-z0-9_]{1,60}$")
_RE_ID = re.compile(r"^[1-9][0-9]{0,11}$")


def id_proposta(valor: str) -> int:
    if not _RE_ID.match(valor or ""):
        raise ErroHttp(400, "Id invalido.")
    return int(valor)


def parametros_para_gravar(lista, atuais: dict[str, float]) -> list[tuple[str, float, float]]:
    """Devolve apenas as mudancas reais: (chave, valor anterior, valor novo)."""
    if not isinstance(lista, list):
        raise ErroHttp(400, "Esperava uma lista de parametros.")
    if len(lista) > LIMITE_LISTA:
        raise ErroHttp(400, "Lista de parametros grande demais.")
    mudancas = []
    for item in lista:
        if not isinstance(item, dict):
            raise ErroHttp(400, "Item de parametro invalido.")
        chave, valor = item.get("chave"), item.get("valor")
        if not isinstance(chave, str) or chave not in atuais:
            raise ErroHttp(400, "Parametro desconhecido: " + str(chave)[:60])
        if (
            isinstance(valor, bool)
            or not isinstance(valor, (int, float))
            or not math.isfinite(valor)
            or valor < 0
            or valor > 1e12
        ):
            raise ErroHttp(400, f"Valor invalido para {chave}.")
        anterior = float(atuais[chave])
        if abs(anterior - valor) < 1e-9:
            continue
        mudancas.append((chave, anterior, float(valor)))
    return mudancas


def _json_campo(x, nome: str) -> str:
    texto = json.dumps(x if isinstance(x, dict) else {}, ensure_ascii=False)
    if len(texto) > LIMITE_CAMPO_JSON:
        raise ErroHttp(413, f"Campo {nome} grande demais.")
    return texto


def proposta_campos(corpo) -> tuple[str, str, str, str, str]:
    """Devolve (cliente, servico, entrada, parametros, resultado) prontos para gravar."""
    if not isinstance(corpo, dict):
        raise ErroHttp(400, "Dados invalidos.")
    cliente = corpo.get("cliente")
    cliente = cliente.strip()[:200] if isinstance(cliente, str) else ""
    if not cliente:
        raise ErroHttp(400, "Informe o cliente.")
    servico = corpo.get("servico") if corpo.get("servico") in SERVICOS else "both"
    return (
        cliente,
        servico,
        _json_campo(corpo.get("entrada"), "entrada"),
        _json_campo(corpo.get("parametros"), "parametros"),
        _json_campo(corpo.get("resultado"), "resultado"),
    )


# ---------- Tabelas (fabricantes e inventario) ----------
LIMITE_TABELA = 50


def _txt(x, nome: str, maximo: int, minimo: int = 1) -> str:
    if not isinstance(x, str) or not (minimo <= len(x.strip()) <= maximo):
        raise ErroHttp(400, f"Texto inválido em {nome}.")
    return x.strip()


def _num(x, nome: str, minimo: float = 0, maximo: float = 1e12) -> float:
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        raise ErroHttp(400, f"Número inválido em {nome}.")
    if not (minimo <= x <= maximo):
        raise ErroHttp(400, f"{nome} fora da faixa permitida.")
    return x


def _linha(linha, tamanho: int, nome: str):
    if not isinstance(linha, list) or len(linha) != tamanho:
        raise ErroHttp(400, f"Cada linha de {nome} deve ter {tamanho} campos.")


def _crescente(linhas, indice: int, nome: str):
    valores = [l[indice] for l in linhas]
    if any(b <= a for a, b in zip(valores, valores[1:])):
        raise ErroHttp(400, f"Os limites de {nome} precisam estar em ordem crescente.")


def _inventario(linhas):
    for l in linhas:
        _linha(l, 5, "inventário")
        _txt(l[0], "nome do grupo", 80)
        if not isinstance(l[1], str) or len(l[1]) > 200:
            raise ErroHttp(400, "Descrição do grupo inválida.")
        _num(l[2], "quantidade", 0, 100000)
        if l[3] not in (0, 1, 2, 3):
            raise ErroHttp(400, "Complexidade deve ser 0 (Simples), 1 (Médio), 2 (Complexo) ou 3 (IoT: ping e porta).")
        if l[4] not in (0, 1, 2):
            raise ErroHttp(400, "Classe no preço deve ser 0 (servidor), 1 (equipamento de rede) ou 2 (não conta).")


def _wazuh(linhas):
    for l in linhas:
        _linha(l, 5, "endpoints Wazuh")
        _txt(l[0], "tipo de endpoint", 80)
        _num(l[1], "agentes", 0, 100000)
        _num(l[2], "eventos indexados por segundo", 0, 1000)
        _num(l[3], "GB por 90 dias", 0, 10000)
        _txt(l[4], "categoria no indexer", 40)


def _zabbix_hw(linhas):
    for l in linhas:
        _linha(l, 4, "faixas Zabbix")
        _num(l[0], "limite de métricas", 1, 1e9)
        _txt(l[1], "nome da faixa", 40)
        _num(l[2], "vCPU", 1, 1024)
        _num(l[3], "RAM (GB)", 1, 4096)
    _crescente(linhas, 0, "faixas de hardware")


def _zabbix_cloud(linhas):
    for l in linhas:
        _linha(l, 3, "faixas Zabbix Cloud")
        _num(l[0], "limite de NVPS", 1, 1e9)
        _txt(l[1], "nome da faixa", 40)
        _num(l[2], "preço (US$)", 0, 1e7)
    _crescente(linhas, 0, "faixas Zabbix Cloud")


def _tiers(linhas):
    """Matriz de tiers: [tipo, nome, status T1..T3, texto T1..T3]."""
    STATUS = {"incluso", "nao", "addon", "sim", ""}
    TIPOS = {"nivel", "funcionalidade", "suporte", "relatorio"}
    for l in linhas:
        _linha(l, 8, "matriz de tiers")
        if l[0] not in TIPOS:
            raise ErroHttp(400, "Tipo de linha inválido na matriz de tiers.")
        _txt(l[1], "nome", 120)
        if l[0] == "nivel":
            if any(x not in ("", None) for x in l[2:]):
                raise ErroHttp(400, "Linha de nível não aceita status.")
            continue
        for st in l[2:5]:
            if st not in STATUS - {""}:
                raise ErroHttp(400, "Status inválido na matriz de tiers.")
        for tx in l[5:8]:
            if tx not in (None, ""):
                _txt(tx, "texto do tier", 120)


VALIDADORES_TABELA = {
    "inventario": _inventario,
    "wazuh_endpoints": _wazuh,
    "zabbix_hw": _zabbix_hw,
    "zabbix_cloud": _zabbix_cloud,
    "tiers_noc": _tiers,
    "tiers_soc": _tiers,
}


def tabela_para_gravar(chave: str, dados) -> str:
    """Valida a tabela pelo tipo dela e devolve o JSON pronto para gravar."""
    if chave not in VALIDADORES_TABELA:
        raise ErroHttp(404, "Tabela desconhecida.")
    if not isinstance(dados, list) or not (1 <= len(dados) <= LIMITE_TABELA):
        raise ErroHttp(400, f"A tabela precisa ter de 1 a {LIMITE_TABELA} linhas.")
    VALIDADORES_TABELA[chave](dados)
    texto = json.dumps(dados, ensure_ascii=False)
    if len(texto) > LIMITE_CAMPO_JSON:
        raise ErroHttp(413, "Tabela grande demais.")
    return texto
