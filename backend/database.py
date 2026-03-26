"""
Gartenpflege Database Module
============================
SQLite with WAL mode + Thread-safe connection pooling for multi-user access.

WAL (Write-Ahead Logging) enables:
- Multiple concurrent readers
- Non-blocking reads during writes
- Better performance for 20+ concurrent users
"""

import sqlite3
import os
import threading
import queue
from contextlib import contextmanager

# Database path - relative to project root
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(PROJECT_ROOT, "data", "Master.db")
UPLOAD_DIR = os.path.join(PROJECT_ROOT, "uploads", "fotos")

# Ensure directories exist
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
os.makedirs(UPLOAD_DIR, exist_ok=True)


class ConnectionPool:
    """Thread-safe SQLite connection pool with WAL mode.

    Each connection is configured for optimal multi-user performance:
    - WAL journal mode (concurrent reads + writes)
    - Busy timeout (wait instead of failing on lock)
    - Synchronous NORMAL (good balance of safety + speed)
    """

    def __init__(self, db_path: str, pool_size: int = 10, busy_timeout_ms: int = 30000):
        self.db_path = db_path
        self.pool_size = pool_size
        self.busy_timeout_ms = busy_timeout_ms
        self._pool = queue.Queue(maxsize=pool_size)
        self._lock = threading.Lock()
        self._created = 0
        self._initialized = False

    def _init_db(self):
        """Initialize database with WAL mode (one-time setup)."""
        if self._initialized:
            return
        with self._lock:
            if self._initialized:
                return
            conn = sqlite3.connect(self.db_path)
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute("PRAGMA busy_timeout=30000")
            conn.execute("PRAGMA cache_size=-64000")  # 64MB cache
            conn.execute("PRAGMA foreign_keys=ON")
            # Optimize WAL checkpoint
            conn.execute("PRAGMA wal_autocheckpoint=1000")
            conn.commit()
            conn.close()
            self._initialized = True

    def _create_connection(self) -> sqlite3.Connection:
        """Create a new database connection with optimal settings."""
        self._init_db()
        conn = sqlite3.connect(
            self.db_path,
            check_same_thread=False,
            timeout=self.busy_timeout_ms / 1000
        )
        conn.row_factory = sqlite3.Row
        # Per-connection pragmas
        conn.execute("PRAGMA busy_timeout=30000")
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    def get_connection(self) -> sqlite3.Connection:
        """Get a connection from the pool or create a new one."""
        try:
            conn = self._pool.get_nowait()
            # Test if connection is still valid
            try:
                conn.execute("SELECT 1")
                return conn
            except sqlite3.Error:
                # Connection is broken, create new one
                pass
        except queue.Empty:
            pass

        # Create new connection if pool not full
        with self._lock:
            if self._created < self.pool_size:
                self._created += 1
                return self._create_connection()

        # Pool is full, wait for a connection to be returned
        return self._pool.get(timeout=self.busy_timeout_ms / 1000)

    def return_connection(self, conn: sqlite3.Connection):
        """Return a connection to the pool."""
        try:
            self._pool.put_nowait(conn)
        except queue.Full:
            # Pool is full, close excess connection
            conn.close()
            with self._lock:
                self._created -= 1

    def close_all(self):
        """Close all connections in the pool."""
        while not self._pool.empty():
            try:
                conn = self._pool.get_nowait()
                conn.close()
            except queue.Empty:
                break
        with self._lock:
            self._created = 0


# Global connection pool
db_pool = ConnectionPool(DB_PATH, pool_size=20, busy_timeout_ms=30000)


@contextmanager
def get_db():
    """Context manager for database access.

    Usage:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM kunden")
            rows = cursor.fetchall()
    """
    conn = db_pool.get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        db_pool.return_connection(conn)


def get_db_connection() -> sqlite3.Connection:
    """Legacy compatibility: Get a single connection.

    IMPORTANT: Caller must close the connection!
    Prefer using `with get_db() as conn:` instead.
    """
    return db_pool.get_connection()


def return_db_connection(conn: sqlite3.Connection):
    """Return a connection obtained via get_db_connection()."""
    db_pool.return_connection(conn)
