from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from . import config


def connect():
    return psycopg.connect(config.DATABASE_URL, row_factory=dict_row, autocommit=True, options="-c timezone=UTC")


def init():
    with connect() as c:
        c.execute((Path(__file__).parent / "schema.sql").read_text())


def one(sql, args=()):
    with connect() as c:
        return c.execute(sql, args).fetchone()


def all(sql, args=()):
    with connect() as c:
        return c.execute(sql, args).fetchall()


def run(sql, args=()):
    with connect() as c:
        return c.execute(sql, args).rowcount
