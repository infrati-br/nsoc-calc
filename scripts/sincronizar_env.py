"""Mantem o .env local em dia com o .env.example, sem tocar nos valores ja preenchidos.

Uso, na pasta do projeto, depois do git pull:
    python3 scripts/sincronizar_env.py

Regras:
- Sem chave nova no .env.example: o .env nao e alterado (nem backup e criado).
- Com chave nova: faz backup do .env (.env.bak-AAAAMMDDHHMMSS) e acrescenta a chave,
  com o comentario que ela tem no exemplo e o valor padrao do exemplo (vazio nos segredos).
- Nunca altera nem apaga um valor que ja existe no .env.
- Chave que esta no .env mas nao no exemplo so e listada, nao e removida.
- Os valores nunca sao impressos: so os nomes das chaves.
"""
import datetime
import os
import pathlib
import re
import shutil
import sys
from dataclasses import dataclass, field

RAIZ = pathlib.Path(__file__).resolve().parent.parent
LINHA_CHAVE = re.compile(r"^\s*([A-Z_][A-Z0-9_]*)\s*=")


@dataclass
class Bloco:
    chave: str
    linhas: list[str] = field(default_factory=list)


def blocos_do_exemplo(texto: str) -> list[Bloco]:
    """Cada chave com os comentarios que a antecedem (sem linha em branco no meio)."""
    saida: list[Bloco] = []
    pendente: list[str] = []
    for linha in texto.splitlines():
        m = LINHA_CHAVE.match(linha)
        if m:
            saida.append(Bloco(m.group(1), pendente + [linha]))
            pendente = []
        elif linha.strip().startswith("#"):
            pendente.append(linha)
        else:
            pendente = []
    return saida


def chaves_presentes(texto: str) -> set[str]:
    return {m.group(1) for linha in texto.splitlines() if (m := LINHA_CHAVE.match(linha))}


def planejar(exemplo: str, atual: str) -> tuple[list[Bloco], list[str]]:
    """Devolve (chaves novas a acrescentar, chaves so no .env)."""
    do_exemplo = blocos_do_exemplo(exemplo)
    nomes_exemplo = {b.chave for b in do_exemplo}
    presentes = chaves_presentes(atual)
    novas = [b for b in do_exemplo if b.chave not in presentes]
    so_no_env = sorted(presentes - nomes_exemplo)
    return novas, so_no_env


def aplicar(env: pathlib.Path, novas: list[Bloco], agora: datetime.datetime) -> pathlib.Path:
    """Faz backup e acrescenta as chaves novas. Devolve o caminho do backup."""
    backup = env.with_name(f".env.bak-{agora:%Y%m%d%H%M%S}")
    shutil.copy2(env, backup)
    os.chmod(backup, 0o600)
    texto = env.read_text(encoding="utf-8")
    if not texto.endswith("\n"):
        texto += "\n"
    trechos = [texto, f"\n# Acrescentado por sincronizar_env.py em {agora:%d/%m/%Y %H:%M}\n"]
    for b in novas:
        trechos.append("\n".join(b.linhas) + "\n")
    env.write_text("".join(trechos), encoding="utf-8")
    os.chmod(env, 0o600)
    return backup


def main(raiz: pathlib.Path = RAIZ, agora: datetime.datetime | None = None) -> int:
    exemplo_path = raiz / ".env.example"
    env_path = raiz / ".env"
    if not env_path.exists():
        print("Não existe .env. Copie o exemplo e preencha: cp .env.example .env")
        return 1
    novas, so_no_env = planejar(exemplo_path.read_text(encoding="utf-8"), env_path.read_text(encoding="utf-8"))
    if so_no_env:
        print("Chaves no .env que não existem mais no exemplo (não foram removidas): " + ", ".join(so_no_env))
    if not novas:
        print(".env em dia: nenhuma chave nova. O arquivo não foi alterado.")
        return 0
    agora = agora or datetime.datetime.now()
    backup = aplicar(env_path, novas, agora)
    print("Chaves novas acrescentadas ao .env: " + ", ".join(b.chave for b in novas))
    print(f"Backup do arquivo anterior: {backup.name}")
    print("Preencha os valores vazios no .env antes de subir o compose.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
