"""
database.py
-----------
Database layer for the Library Management System.

Primary backend : MySQL  (database: library_management_system)
Fallback backend: SQLite (library.db) - used automatically when MySQL
                  is unreachable, so the project always runs smoothly.

Connection settings come from environment variables / .env:
    DB_HOST, DB_USER, DB_PASSWORD, DB_NAME, DB_PORT, DB_BACKEND

Usage:
    from database import get_db, close_db, init_database, DB_BACKEND
"""

import os
import sqlite3
import mysql.connector
from flask import g, current_app

# Load .env if present (optional, python-dotenv)
try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SQLITE_PATH = os.path.join(BASE_DIR, "library.db")

# Resolved at runtime: "mysql" or "sqlite"
DB_BACKEND = os.getenv("DB_BACKEND", "auto").lower()   # auto | mysql | sqlite
_backend_probed = False


def _mysql_config():
    cfg = {
        "host": os.getenv("DB_HOST", "localhost"),
        "user": os.getenv("DB_USER", "root"),
        "password": os.getenv("DB_PASSWORD", ""),
        "port": int(os.getenv("DB_PORT", "3306")),
        "autocommit": False,
    }
    return cfg


def _probe_backend():
    """Decide which backend to use. MySQL preferred; SQLite on failure."""
    global DB_BACKEND, _backend_probed
    if _backend_probed:
        return
    _backend_probed = True
    if DB_BACKEND == "sqlite":
        return
    if DB_BACKEND == "mysql":
        # still verify; raise loudly if it fails
        mysql.connector.connect(database=os.getenv("DB_NAME", "library_management_system"),
                                 **_mysql_config()).close()
        return
    # auto: try MySQL, fall back to SQLite
    try:
        mysql.connector.connect(database=os.getenv("DB_NAME", "library_management_system"),
                                 **_mysql_config()).close()
        DB_BACKEND = "mysql"
        print("[db] Connected to MySQL.")
    except Exception as e:
        DB_BACKEND = "sqlite"
        print(f"[db] MySQL unavailable ({e.__class__.__name__}). "
              "Falling back to SQLite (library.db). "
              "Set DB_PASSWORD in .env to use MySQL.")


class _SqliteCursor:
    """Wraps sqlite3 cursor: translates %s placeholders to ? and
    ignores the dictionary flag (Row factory already returns mappings)."""
    def __init__(self, cur):
        self._cur = cur

    def execute(self, sql, params=None):
        sql = sql.replace("%s", "?")
        if params is None:
            return self._cur.execute(sql)
        return self._cur.execute(sql, tuple(params) if not isinstance(params, tuple) else params)

    def executemany(self, sql, params):
        return self._cur.executemany(sql.replace("%s", "?"), params)

    def __getattr__(self, name):
        return getattr(self._cur, name)


class _SqliteDB:
    """Minimal DB-API-like wrapper giving the same surface we use:
    cursor(dictionary=True), commit(), rollback(), close()."""
    def __init__(self, path):
        self._conn = sqlite3.connect(path)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")

    def cursor(self, dictionary=False):
        return _SqliteCursor(self._conn.cursor())

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()


def get_db():
    """Return a per-request DB connection (stored on flask.g)."""
    _probe_backend()
    if "db" not in g:
        if DB_BACKEND == "sqlite":
            g.db = _SqliteDB(SQLITE_PATH)
        else:
            g.db = mysql.connector.connect(
                database=os.getenv("DB_NAME", "library_management_system"),
                **_mysql_config())
    return g.db


def close_db(e=None):
    """Close the database connection at the end of the request."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def _run_sql_file(conn_cursor_execute, path):
    with open(path, "r", encoding="utf-8") as f:
        script = f.read()
    # split on ';' and execute each statement
    for stmt in script.split(";"):
        stmt = stmt.strip()
        if stmt:
            conn_cursor_execute(stmt)


def init_database():
    """Create database/tables and load sample data (idempotent)."""
    _probe_backend()

    if DB_BACKEND == "sqlite":
        db = _SqliteDB(SQLITE_PATH)
        cur = db.cursor()
        _run_sql_file(cur.execute, os.path.join(BASE_DIR, "schema_sqlite.sql"))
        db.commit()
        db.close()
        return

    # ---- MySQL ----
    cfg = _mysql_config()
    db_name = os.getenv("DB_NAME", "library_management_system")
    conn = mysql.connector.connect(**cfg)
    cursor = conn.cursor()
    cursor.execute(
        f"CREATE DATABASE IF NOT EXISTS `{db_name}` "
        "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
    )
    conn.commit()
    cursor.close()
    conn.close()

    conn = mysql.connector.connect(database=db_name, **cfg)
    cursor = conn.cursor()
    _run_sql_file(cursor.execute, os.path.join(BASE_DIR, "schema.sql"))
    conn.commit()
    cursor.close()
    conn.close()
