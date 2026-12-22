"""Sincronizacao do .env com o .env.example: so acrescenta chave nova, nunca mexe nos valores."""
import datetime
import importlib.util
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("sincronizar_env", ROOT / "scripts" / "sincronizar_env.py")
sinc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sinc)

EXEMPLO = """# Copie para .env e preencha.

# Cloudflare D1
CF_ACCOUNT_ID=1ad17fbeb02f40d66f29b604974b9d80
# API token com permissao: Account > D1 > Edit
CF_API_TOKEN=

# Cloudflare Access
CF_ACCESS_TEAM_DOMAIN=infrati.cloudflareaccess.com
CF_ACCESS_AUD=
NOVA_CHAVE=padrao-novo
"""

AGORA = datetime.datetime(2026, 12, 21, 19, 5, 7)


def _arquivos(tmp_path, env):
    (tmp_path / ".env.example").write_text(EXEMPLO, encoding="utf-8")
    (tmp_path / ".env").write_text(env, encoding="utf-8")
    return tmp_path / ".env"


def test_chave_nova_e_acrescentada_com_o_comentario_e_o_valor_padrao(tmp_path):
    env = _arquivos(tmp_path, "CF_ACCOUNT_ID=conta\nCF_API_TOKEN=segredo-real\nCF_ACCESS_TEAM_DOMAIN=t\nCF_ACCESS_AUD=aud\n")
    assert sinc.main(tmp_path, AGORA) == 0
    texto = env.read_text(encoding="utf-8")
    assert "NOVA_CHAVE=padrao-novo" in texto
    assert "# Acrescentado por sincronizar_env.py em 21/12/2026 19:05" in texto


def test_valores_ja_preenchidos_nao_mudam(tmp_path):
    env = _arquivos(tmp_path, "CF_ACCOUNT_ID=conta-antiga\nCF_API_TOKEN=segredo-real\nCF_ACCESS_TEAM_DOMAIN=outro.dominio\nCF_ACCESS_AUD=aud-real\n")
    sinc.main(tmp_path, AGORA)
    texto = env.read_text(encoding="utf-8")
    assert "CF_ACCOUNT_ID=conta-antiga" in texto
    assert "CF_API_TOKEN=segredo-real" in texto
    assert "CF_ACCESS_TEAM_DOMAIN=outro.dominio" in texto
    assert "CF_ACCESS_AUD=aud-real" in texto


def test_sem_chave_nova_o_arquivo_fica_intocado_e_nao_ha_backup(tmp_path):
    atual = "CF_ACCOUNT_ID=a\nCF_API_TOKEN=b\nCF_ACCESS_TEAM_DOMAIN=c\nCF_ACCESS_AUD=d\nNOVA_CHAVE=e\n"
    env = _arquivos(tmp_path, atual)
    antes = env.stat().st_mtime_ns
    assert sinc.main(tmp_path, AGORA) == 0
    assert env.read_text(encoding="utf-8") == atual
    assert env.stat().st_mtime_ns == antes
    assert not list(tmp_path.glob(".env.bak-*"))


def test_backup_guarda_o_conteudo_original_com_permissao_restrita(tmp_path):
    original = "CF_ACCOUNT_ID=a\nCF_API_TOKEN=segredo\nCF_ACCESS_TEAM_DOMAIN=c\nCF_ACCESS_AUD=d\n"
    env = _arquivos(tmp_path, original)
    sinc.main(tmp_path, AGORA)
    backups = list(tmp_path.glob(".env.bak-*"))
    assert [b.name for b in backups] == [".env.bak-20261221190507"]
    assert backups[0].read_text(encoding="utf-8") == original
    assert oct(backups[0].stat().st_mode & 0o777) == "0o600"


def test_chave_so_no_env_e_listada_e_nao_removida(tmp_path):
    env = _arquivos(tmp_path, "CF_ACCOUNT_ID=a\nCF_API_TOKEN=b\nCF_ACCESS_TEAM_DOMAIN=c\nCF_ACCESS_AUD=d\nANTIGA=x\nNOVA_CHAVE=e\n")
    novas, so_no_env = sinc.planejar(EXEMPLO, env.read_text(encoding="utf-8"))
    assert novas == []
    assert so_no_env == ["ANTIGA"]
    sinc.main(tmp_path, AGORA)
    assert "ANTIGA=x" in env.read_text(encoding="utf-8")


def test_sem_env_orienta_a_copiar_o_exemplo(tmp_path, capsys):
    (tmp_path / ".env.example").write_text(EXEMPLO, encoding="utf-8")
    assert sinc.main(tmp_path, AGORA) == 1
    assert "cp .env.example .env" in capsys.readouterr().out


def test_segredo_nunca_e_inventado_pelo_exemplo(tmp_path):
    # Chave nova com valor vazio no exemplo entra vazia: o script nao gera segredo.
    exemplo = "CF_API_TOKEN=\nNOVO_SEGREDO=\n"
    (tmp_path / ".env.example").write_text(exemplo, encoding="utf-8")
    (tmp_path / ".env").write_text("CF_API_TOKEN=x\n", encoding="utf-8")
    sinc.main(tmp_path, AGORA)
    assert "NOVO_SEGREDO=\n" in (tmp_path / ".env").read_text(encoding="utf-8")
