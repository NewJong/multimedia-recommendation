import os, time, threading, psycopg2, psycopg2.extras
from psycopg2.pool import ThreadedConnectionPool, PoolError
from decimal import Decimal
from datetime import datetime

DB_URL = os.getenv("DATABASE_URL")

_cache: dict = {}

_POOL_MIN = 4
_POOL_MAX = 20
_IDLE_PING_SEC = 60

_pool: ThreadedConnectionPool | None = None
_pool_lock = threading.Lock()
_last_used: dict[int, float] = {}

_CONNECT_KW = dict(
    cursor_factory=psycopg2.extras.RealDictCursor,
    keepalives=1, keepalives_idle=30, keepalives_interval=10, keepalives_count=3,
)


def _get_pool() -> ThreadedConnectionPool:
    global _pool
    if _pool is None:
        with _pool_lock:
            if _pool is None:
                _pool = ThreadedConnectionPool(_POOL_MIN, _POOL_MAX, DB_URL, **_CONNECT_KW)
    return _pool


def _alive(conn) -> bool:
    if conn.closed:
        return False
    last = _last_used.get(id(conn))
    if last is None or time.monotonic() - last < _IDLE_PING_SEC:
        return True
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
        conn.rollback()
        return True
    except Exception:
        return False


class _PooledConn:
    def __init__(self, conn, pooled: bool):
        self._conn = conn
        self._pooled = pooled
        self._released = False

    def __getattr__(self, name):
        return getattr(self._conn, name)

    def __enter__(self):
        self._conn.__enter__()
        return self

    def __exit__(self, *exc):
        return self._conn.__exit__(*exc)

    def close(self):
        if self._released:
            return
        self._released = True
        conn = self._conn
        if not self._pooled:
            conn.close()
            return
        broken = bool(conn.closed)
        if not broken:
            try:
                conn.rollback()
            except Exception:
                broken = True
        if not broken:
            _last_used[id(conn)] = time.monotonic()
        else:
            _last_used.pop(id(conn), None)
        try:
            _get_pool().putconn(conn, close=broken)
        except Exception:
            pass

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass


def get_conn():
    pool = _get_pool()
    for _ in range(3):
        try:
            conn = pool.getconn()
        except PoolError:
            break
        if _alive(conn):
            return _PooledConn(conn, pooled=True)
        _last_used.pop(id(conn), None)
        pool.putconn(conn, close=True)
    return _PooledConn(psycopg2.connect(DB_URL, **_CONNECT_KW), pooled=False)


def warm_pool():
    get_conn().close()

def serialize_rows(rows: list) -> list:
    result = []
    for row in rows:
        clean = {}
        for k, v in row.items():
            if isinstance(v, Decimal):  clean[k] = float(v)
            elif isinstance(v, datetime): clean[k] = v.isoformat()
            else:                        clean[k] = v
        result.append(clean)
    return result

def cached_query(key: str, sql: str) -> list:
    if key not in _cache:
        conn = get_conn()
        cur  = conn.cursor()
        cur.execute(sql)
        _cache[key] = serialize_rows(cur.fetchall())
        cur.close(); conn.close()
    return _cache[key]
