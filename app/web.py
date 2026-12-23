"""Aplicacao Flask: mesmas rotas e regras da versao Worker."""
import base64
import json
import logging
import os

from flask import Flask, Response, abort, g, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException

from . import acesso
from . import exportacao
from . import pentest as pt
from . import validacao as v
from .config import Config
from .d1 import D1
from .erros import ErroHttp

VERSAO = "1.1.0"
log = logging.getLogger("noc_soc")

CABECALHOS_SEGURANCA = {
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; "
        "img-src data:; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Strict-Transport-Security": "max-age=31536000",
}

PASTA_STATIC = os.path.join(os.path.dirname(__file__), "static")
OPENAPI_ARQUIVO = os.path.join(os.path.dirname(__file__), "openapi.json")
# Scripts e estilos das telas ficam em arquivos (a CSP nao aceita codigo inline). So estes tipos sao servidos.
TIPOS_RECURSO = {"js": "application/javascript", "css": "text/css"}

SQL_PARAMETROS = (
    "SELECT chave, valor, unidade, grupo, rotulo, fonte, status, atualizado_em "
    "FROM parametros ORDER BY grupo, chave"
)
SQL_TABELAS_PENTEST = "SELECT chave, json, rotulo, fonte, status FROM tabelas WHERE chave IN ('pentest_alvos', 'pentest_modalidades')"


def carregar_pentest(db):
    """Le os parametros e as tabelas do pentest. Sem a migracao 013, responde 409."""
    linhas, _ = db.run(SQL_PARAMETROS)
    pentest_linhas = [l for l in linhas if l.get("grupo") == "pentest"]
    numeros = {l["chave"]: float(l["valor"]) for l in pentest_linhas}
    tabelas, _ = db.run(SQL_TABELAS_PENTEST)
    dados = {t["chave"]: t for t in tabelas}
    if not all(c in numeros for c in pt.PARAMETROS) or not {"pentest_alvos", "pentest_modalidades"} <= set(dados):
        raise ErroHttp(409, "Parâmetros do pentest ainda não cadastrados: a migração 013 precisa ser aplicada.")
    alvos_linhas = json.loads(dados["pentest_alvos"]["json"])
    modal_linhas = json.loads(dados["pentest_modalidades"]["json"])
    return {
        "numeros": numeros,
        "parametros": pentest_linhas,
        "alvos": {l[0]: {"nome": l[1], "unidade": l[2], "horas": l[3], "fonte": l[4]} for l in alvos_linhas},
        "modalidades": {l[0]: {"nome": l[1], "fator": l[2], "fonte": l[3]} for l in modal_linhas},
        "alvos_linhas": alvos_linhas,
        "modalidades_linhas": modal_linhas,
    }


def carregar_pagina() -> str:
    with open(os.path.join(PASTA_STATIC, "index.html"), encoding="utf-8") as f:
        html = f.read()
    with open(os.path.join(PASTA_STATIC, "logo-infrati.png"), "rb") as f:
        logo = "data:image/png;base64," + base64.b64encode(f.read()).decode()
    return html.replace("__LOGO_SRC__", logo)


def pagina_estatica(nome: str) -> Response:
    with open(os.path.join(PASTA_STATIC, nome), encoding="utf-8") as f:
        html = f.read()
    return Response(html, mimetype="text/html", headers={"Content-Type": "text/html; charset=utf-8"})


def create_app(config: Config | None = None, banco=None) -> Flask:
    cfg = config or Config.from_env()
    db = banco or D1(cfg.cf_account, cfg.d1_db, cfg.cf_token)
    pagina = carregar_pagina()

    # Sem rota /static: as paginas sao servidas por nome fixo, atras do Access.
    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = v.LIMITE_CORPO

    def exigir_json():
        if request.mimetype != "application/json":
            raise ErroHttp(415, "Envie JSON.")

    def ler_json():
        exigir_json()
        try:
            return request.get_json(force=True, silent=False)
        except HTTPException:
            raise  # ex.: 413, corpo grande demais
        except Exception:
            raise ErroHttp(400, "JSON invalido.")

    validar_acesso = bool(cfg.cf_access_team and cfg.cf_access_aud)
    if not validar_acesso:
        log.warning("CF_ACCESS_TEAM_DOMAIN e CF_ACCESS_AUD nao definidos: o token do Access NAO e validado")

    @app.before_request
    def autenticar():
        if request.path == "/api/saude" and request.method == "GET":
            return None
        if not validar_acesso:
            # Sem configuracao (desenvolvimento e testes): usa o cabecalho, sem validar.
            g.usuario = request.headers.get("Cf-Access-Authenticated-User-Email") or "desconhecido"
            return None
        token = request.headers.get("Cf-Access-Jwt-Assertion") or request.cookies.get("CF_Authorization")
        if not token:
            raise ErroHttp(401, "Acesso negado: entre pelo Cloudflare Access.")
        try:
            declaracoes = acesso.validar(token, cfg.cf_access_team, cfg.cf_access_aud)
        except Exception as e:
            log.warning("token do Access recusado: %s", type(e).__name__)
            raise ErroHttp(401, "Acesso negado: token do Cloudflare Access invalido.")
        # Quem fez a alteracao: e-mail assinado pelo Access, nao o cabecalho que qualquer cliente envia.
        g.usuario = declaracoes.get("email") or "desconhecido"
        return None

    @app.after_request
    def cabecalhos(resp):
        for nome, valor in CABECALHOS_SEGURANCA.items():
            resp.headers[nome] = valor
        resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.errorhandler(ErroHttp)
    def erro_app(e):
        return jsonify(erro=e.mensagem), e.status

    @app.errorhandler(HTTPException)
    def erro_http(e):
        mensagens = {413: "Corpo grande demais.", 404: "Rota nao encontrada.", 405: "Metodo nao permitido."}
        return jsonify(erro=mensagens.get(e.code, e.description)), e.code

    @app.errorhandler(Exception)
    def erro_interno(e):
        log.exception("erro interno: %s", e)
        return jsonify(erro="Erro interno. Veja os logs do servidor."), 500

    @app.get("/api/saude")
    def saude():
        return jsonify(ok=True, versao=VERSAO)

    with open(OPENAPI_ARQUIVO, encoding="utf-8") as f:
        especificacao = json.load(f)

    @app.get("/api/openapi.json")
    def openapi_json():
        return jsonify(especificacao)

    @app.get("/recursos/<tipo>/<nome>")
    def recurso(tipo, nome):
        if tipo not in TIPOS_RECURSO:
            abort(404)
        return send_from_directory(os.path.join(PASTA_STATIC, tipo), nome, mimetype=TIPOS_RECURSO[tipo])

    @app.get("/")
    @app.get("/index.html")
    def pagina_inicial():
        return Response(pagina, mimetype="text/html", headers={"Content-Type": "text/html; charset=utf-8"})

    @app.get("/api/parametros")
    def listar_parametros():
        linhas, _ = db.run(SQL_PARAMETROS)
        return jsonify(linhas)

    @app.put("/api/parametros")
    def gravar_parametros():
        linhas, _ = db.run(SQL_PARAMETROS)
        atuais = {r["chave"]: float(r["valor"]) for r in linhas}
        mudancas = v.parametros_para_gravar(ler_json(), atuais)
        for chave, anterior, novo in mudancas:
            db.run("UPDATE parametros SET valor = ?, atualizado_em = datetime('now') WHERE chave = ?", (novo, chave))
            db.run(
                "INSERT INTO auditoria (chave, valor_anterior, valor_novo, usuario) VALUES (?, ?, ?, ?)",
                (chave, anterior, novo, g.usuario),
            )
        return jsonify(alterados=len(mudancas))

    @app.get("/api/propostas")
    def listar_propostas():
        linhas, _ = db.run(
            "SELECT id, cliente, servico, resultado, criado_por, criado_em FROM propostas ORDER BY id DESC LIMIT 200"
        )
        return jsonify(linhas)

    @app.post("/api/propostas")
    def criar_proposta():
        cliente, servico, entrada, parametros, resultado = v.proposta_campos(ler_json())
        _, meta = db.run(
            "INSERT INTO propostas (cliente, servico, entrada, parametros, resultado, criado_por) VALUES (?, ?, ?, ?, ?, ?)",
            (cliente, servico, entrada, parametros, resultado, g.usuario),
        )
        return jsonify(id=meta.get("last_row_id"))

    @app.get("/api/propostas/<pid>")
    def obter_proposta(pid):
        pid = v.id_proposta(pid)
        linhas, _ = db.run("SELECT * FROM propostas WHERE id = ?", (pid,))
        if not linhas:
            return jsonify(erro="Proposta nao encontrada."), 404
        return jsonify(linhas[0])

    @app.get("/api/propostas/<pid>/xlsx")
    def exportar_proposta(pid):
        pid = v.id_proposta(pid)
        modo = request.args.get("modo", "cliente")
        if modo not in exportacao.MODOS:
            raise ErroHttp(400, "Modo invalido.")
        linhas, _ = db.run("SELECT * FROM propostas WHERE id = ?", (pid,))
        if not linhas:
            raise ErroHttp(404, "Proposta nao encontrada.")
        if modo == "interno":
            log.info("exportacao interna da proposta %s por %s", pid, g.usuario)
        dados = exportacao.gerar_xlsx(linhas[0], pid, modo)
        nome = exportacao.nome_arquivo(pid, linhas[0].get("cliente", ""), modo)
        return Response(
            dados,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{nome}"'},
        )

    @app.delete("/api/propostas/<pid>")
    def excluir_proposta(pid):
        # Cabecalho personalizado: um site externo nao consegue envia-lo sem CORS.
        if request.headers.get("X-Requested-With") != "calc":
            raise ErroHttp(400, "Requisicao invalida.")
        pid = v.id_proposta(pid)
        _, meta = db.run("DELETE FROM propostas WHERE id = ?", (pid,))
        excluidas = meta.get("changes", 0)
        if excluidas:
            # Historico: toda exclusao fica registrada com quem fez (A09).
            db.run(
                "INSERT INTO auditoria (chave, valor_anterior, valor_novo, usuario) VALUES (?, ?, ?, ?)",
                ("proposta:" + str(pid), None, None, g.usuario),
            )
        return jsonify(excluidas=excluidas, id=pid, excluido_por=g.usuario)

    @app.get("/api/tabelas")
    def listar_tabelas():
        linhas, _ = db.run("SELECT chave, json, rotulo, fonte, status, atualizado_em FROM tabelas ORDER BY chave")
        return jsonify([{**{k: l[k] for k in ("chave", "rotulo", "fonte", "status", "atualizado_em")},
                         "dados": json.loads(l["json"])} for l in linhas])

    @app.put("/api/tabelas/<chave>")
    def gravar_tabela(chave):
        corpo = ler_json()
        if not isinstance(corpo, dict):
            raise ErroHttp(400, "Dados invalidos.")
        linhas, _ = db.run("SELECT json FROM tabelas WHERE chave = ?", (chave,))
        if not linhas:
            raise ErroHttp(404, "Tabela desconhecida.")
        novo = v.tabela_para_gravar(chave, corpo.get("dados"))
        anterior = linhas[0]["json"]
        if anterior == novo:
            return jsonify(alterada=False)
        db.run("UPDATE tabelas SET json = ?, atualizado_em = datetime('now') WHERE chave = ?", (novo, chave))
        db.run(
            "INSERT INTO auditoria (chave, valor_anterior, valor_novo, usuario) VALUES (?, ?, ?, ?)",
            ("tabela:" + chave, anterior, novo, g.usuario),
        )
        return jsonify(alterada=True)

    @app.get("/parametros")
    def pagina_parametros():
        return pagina_estatica("parametros.html")

    @app.get("/propostas")
    def pagina_propostas():
        return pagina_estatica("propostas.html")

    @app.get("/documentacao")
    def pagina_documentacao():
        return pagina_estatica("documentacao.html")

    @app.get("/tiers")
    def pagina_tiers():
        return pagina_estatica("tiers.html")

    @app.get("/graficos")
    def pagina_graficos():
        return pagina_estatica("graficos.html")

    @app.get("/pentest")
    def pagina_pentest():
        return pagina_estatica("pentest.html")

    @app.get("/pentest/parametros")
    def pagina_pentest_parametros():
        return pagina_estatica("pentest_parametros.html")

    @app.get("/api/pentest/configuracao")
    def pentest_configuracao():
        c = carregar_pentest(db)
        return jsonify(parametros=c["parametros"], alvos=c["alvos_linhas"], modalidades=c["modalidades_linhas"])

    @app.post("/api/pentest/calcular")
    def pentest_calcular():
        cotacao = v.pentest_cotacao(ler_json())
        c = carregar_pentest(db)
        try:
            resultado = pt.calcular(cotacao["itens"], cotacao["projeto"], c["numeros"], c["alvos"], c["modalidades"])
        except ValueError as e:
            raise ErroHttp(400, str(e))
        return jsonify(resultado)

    return app
