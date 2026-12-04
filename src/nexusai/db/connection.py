"""Database connection and pooling abstraction supporting PostgreSQL and SQLite."""

from __future__ import annotations

import logging
import re
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional, Tuple, Union

logger = logging.getLogger(__name__)

# Pattern to translate %s placeholders to ? for SQLite
_SQL_PERCENT_S_PATTERN = re.compile(r"%s")
# Pattern to translate ? placeholders to %s for PostgreSQL
_SQL_QMARK_PATTERN = re.compile(r"\?")


class RowDict(dict):
    """Dictionary subclass supporting both string key and integer index access."""

    def __init__(self, data: Dict[str, Any], col_order: Optional[List[str]] = None) -> None:
        super().__init__(data)
        self._col_order = col_order or list(data.keys())

    def __getitem__(self, key: Any) -> Any:
        if isinstance(key, int):
            if 0 <= key < len(self._col_order):
                return self[self._col_order[key]]
            raise IndexError(f"Index {key} out of range (columns: {self._col_order})")
        return super().__getitem__(key)


class WrappedCursor:
    """Cursor wrapper delivering consistent dictionary-like row results."""

    def __init__(self, raw_cursor: Any, is_sqlite: bool) -> None:
        self._cursor = raw_cursor
        self._is_sqlite = is_sqlite

    def execute(self, sql: str, params: Optional[Union[Tuple[Any, ...], List[Any]]] = None) -> WrappedCursor:
        if self._is_sqlite and params:
            sql = _SQL_PERCENT_S_PATTERN.sub("?", sql)
        elif not self._is_sqlite and params:
            sql = _SQL_QMARK_PATTERN.sub("%s", sql)
        if params is not None:
            self._cursor.execute(sql, params)
        else:
            self._cursor.execute(sql)
        return self

    def executemany(self, sql: str, seq_of_params: List[Union[Tuple[Any, ...], List[Any]]]) -> WrappedCursor:
        if self._is_sqlite and seq_of_params:
            sql = _SQL_PERCENT_S_PATTERN.sub("?", sql)
        elif not self._is_sqlite and seq_of_params:
            sql = _SQL_QMARK_PATTERN.sub("%s", sql)
        self._cursor.executemany(sql, seq_of_params)
        return self

    def _wrap_row(self, row: Any) -> Optional[RowDict]:
        if row is None:
            return None
        if self._is_sqlite:
            # sqlite3.Row has .keys()
            colnames = row.keys() if hasattr(row, "keys") else None
            return RowDict(dict(row), list(colnames) if colnames else None)
        if hasattr(self._cursor, "description") and self._cursor.description:
            colnames = [d[0] for d in self._cursor.description]
            if isinstance(row, dict):
                return RowDict(row, colnames)
            return RowDict(dict(zip(colnames, row)), colnames)
        if isinstance(row, dict):
            return RowDict(row)
        return RowDict(dict(row))

    def fetchone(self) -> Optional[RowDict]:
        row = self._cursor.fetchone()
        return self._wrap_row(row)

    def fetchall(self) -> List[RowDict]:
        rows = self._cursor.fetchall()
        if not rows:
            return []
        return [self._wrap_row(r) for r in rows if r is not None]

    @property
    def rowcount(self) -> int:
        return self._cursor.rowcount

    def close(self) -> None:
        try:
            self._cursor.close()
        except Exception:
            pass

    def __iter__(self) -> Generator[RowDict, None, None]:
        while True:
            row = self.fetchone()
            if row is None:
                break
            yield row


class WrappedConnection:
    """Connection wrapper abstracting transactions, queries, and connection release."""

    def __init__(self, raw_conn: Any, is_sqlite: bool, pool: Optional[Any] = None) -> None:
        self._conn = raw_conn
        self.is_sqlite = is_sqlite
        self._pool = pool
        self._in_transaction = False
        self._released = False

    def cursor(self) -> WrappedCursor:
        return WrappedCursor(self._conn.cursor(), self.is_sqlite)

    def execute(self, sql: str, params: Optional[Union[Tuple[Any, ...], List[Any]]] = None) -> WrappedCursor:
        cur = self.cursor()
        cur.execute(sql, params)
        return cur

    def executemany(self, sql: str, seq_of_params: List[Union[Tuple[Any, ...], List[Any]]]) -> WrappedCursor:
        cur = self.cursor()
        cur.executemany(sql, seq_of_params)
        return cur

    def fetchone(self, sql: str, params: Optional[Union[Tuple[Any, ...], List[Any]]] = None) -> Optional[RowDict]:
        cur = self.execute(sql, params)
        try:
            return cur.fetchone()
        finally:
            cur.close()

    def fetchall(self, sql: str, params: Optional[Union[Tuple[Any, ...], List[Any]]] = None) -> List[RowDict]:
        cur = self.execute(sql, params)
        try:
            return cur.fetchall()
        finally:
            cur.close()

    def commit(self) -> None:
        self._conn.commit()

    def rollback(self) -> None:
        self._conn.rollback()

    def release(self) -> None:
        if self._released:
            return
        self._released = True
        if self._pool and not self.is_sqlite:
            try:
                self._pool.putconn(self._conn)
            except Exception:
                pass

    def __del__(self) -> None:
        if not getattr(self, "_released", True) and not getattr(self, "is_sqlite", True) and getattr(self, "_pool", None):
            try:
                self.rollback()
            except Exception:
                pass
            self.release()

    def __enter__(self) -> WrappedConnection:
        self._in_transaction = True
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self._in_transaction = False
        try:
            if exc_type is not None:
                self.rollback()
            else:
                self.commit()
        finally:
            if not self.is_sqlite:
                self.release()


class DatabasePool:
    """Manages database connection pooling across PostgreSQL and SQLite."""

    def __init__(self, database_url: Optional[str] = None, db_path: Optional[Union[str, Path]] = None) -> None:
        self.database_url = database_url
        self.db_path = Path(db_path) if db_path else None
        self._psycopg_pool: Any = None
        self._local = threading.local()

        if self.database_url and (
            self.database_url.startswith("postgresql://") or self.database_url.startswith("postgres://")
        ):
            self.is_postgres = True
            self._init_postgres_pool()
        else:
            self.is_postgres = False
            if not self.db_path:
                if self.database_url and self.database_url.startswith("sqlite:///"):
                    self.db_path = Path(self.database_url.replace("sqlite:///", ""))
                else:
                    self.db_path = Path("./data/nexusai.db")
            self.db_path.parent.mkdir(parents=True, exist_ok=True)

    def _init_postgres_pool(self) -> None:
        try:
            from psycopg.rows import dict_row
            from psycopg_pool import ConnectionPool

            self._psycopg_pool = ConnectionPool(
                conninfo=self.database_url,
                min_size=2,
                max_size=20,
                kwargs={"row_factory": dict_row},
                open=False,
            )
            self._psycopg_pool.open()
            logger.info("Initialized PostgreSQL connection pool")
        except Exception as e:
            logger.warning(f"Failed to open PostgreSQL pool: {e}. Falling back to SQLite.")
            self.is_postgres = False
            if not self.db_path:
                self.db_path = Path("./data/nexusai.db")
            self.db_path.parent.mkdir(parents=True, exist_ok=True)

    def get_connection(self) -> WrappedConnection:
        if self.is_postgres and self._psycopg_pool:
            raw_conn = self._psycopg_pool.getconn()
            return WrappedConnection(raw_conn, is_sqlite=False, pool=self._psycopg_pool)
        else:
            if not hasattr(self._local, "conn") or self._local.conn is None:
                raw_conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
                raw_conn.row_factory = sqlite3.Row
                raw_conn.execute("PRAGMA foreign_keys = ON")
                raw_conn.execute("PRAGMA journal_mode = WAL")
                raw_conn.execute("PRAGMA synchronous = NORMAL")
                self._local.conn = raw_conn
            return WrappedConnection(self._local.conn, is_sqlite=True)

    @contextmanager
    def connection(self) -> Generator[WrappedConnection, None, None]:
        conn = self.get_connection()
        try:
            with conn:
                yield conn
        finally:
            if not conn.is_sqlite:
                conn.release()

    def close(self) -> None:
        if self._psycopg_pool:
            try:
                self._psycopg_pool.close()
            except Exception:
                pass
        if hasattr(self._local, "conn") and self._local.conn:
            try:
                self._local.conn.close()
            except Exception:
                pass
            self._local.conn = None


_GLOBAL_POOL: Optional[DatabasePool] = None
_POOL_LOCK = threading.Lock()


def get_db_pool() -> DatabasePool:
    global _GLOBAL_POOL
    if _GLOBAL_POOL is None:
        with _POOL_LOCK:
            if _GLOBAL_POOL is None:
                from nexusai.config import get_settings

                settings = get_settings()
                _GLOBAL_POOL = DatabasePool(
                    database_url=settings.database_url,
                    db_path=settings.db_path,
                )
    return _GLOBAL_POOL


def reset_db_pool() -> None:
    global _GLOBAL_POOL
    with _POOL_LOCK:
        if _GLOBAL_POOL is not None:
            _GLOBAL_POOL.close()
            _GLOBAL_POOL = None
