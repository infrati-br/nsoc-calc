"""Sobe a aplicacao Flask real com o banco SQLite de teste (imita o D1).

Uso: python servidor_local.py caminho.db porta
"""
import os
import sqlite3
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from werkzeug.serving import make_server  # noqa: E402

from app.config import Config  # noqa: E402
from app.web import create_app  # noqa: E402


class SqliteD1:
    """Mesma interface do cliente D1: run(sql, params) -> (linhas, meta)."""

    def __init__(self, caminho):
        self.con = sqlite3.connect(caminho, check_same_thread=False)
        self.con.row_factory = sqlite3.Row

    def run(self, sql, params=()):
        cur = self.con.execute(sql, tuple(params))
        linhas = [dict(r) for r in cur.fetchall()] if cur.description else []
        self.con.commit()
        return linhas, {"changes": cur.rowcount, "last_row_id": cur.lastrowid}


def main():
    caminho, porta = sys.argv[1], int(sys.argv[2])
    app = create_app(
        config=Config("a", "d", "k"),
        banco=SqliteD1(caminho),
    )
    make_server("127.0.0.1", porta, app).serve_forever()


if __name__ == "__main__":
    main()
