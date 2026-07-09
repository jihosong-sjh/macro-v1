import sqlite3
from pathlib import Path

from macro.collectors.base import ProductRank

SCHEMA = """
CREATE TABLE IF NOT EXISTS keywords (
    id INTEGER PRIMARY KEY,
    text TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY,
    platform TEXT NOT NULL,
    product_id TEXT NOT NULL,
    name TEXT NOT NULL,
    mall_name TEXT NOT NULL DEFAULT '',
    url TEXT NOT NULL DEFAULT '',
    brand TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL DEFAULT '',
    UNIQUE (platform, product_id)
);

CREATE TABLE IF NOT EXISTS snapshots (
    id INTEGER PRIMARY KEY,
    keyword_id INTEGER NOT NULL REFERENCES keywords(id) ON DELETE CASCADE,
    product_pk INTEGER NOT NULL REFERENCES products(id),
    rank INTEGER NOT NULL,
    price INTEGER NOT NULL,
    review_count INTEGER,
    rating REAL,
    captured_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_snapshots_kw_time
    ON snapshots (keyword_id, captured_at);
"""


def connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    return conn


# --- 키워드 ---

def add_keyword(conn: sqlite3.Connection, text: str) -> bool:
    """추가되면 True, 이미 있으면 False."""
    cur = conn.execute(
        "INSERT OR IGNORE INTO keywords (text) VALUES (?)", (text.strip(),)
    )
    conn.commit()
    return cur.rowcount > 0


def list_keywords(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT id, text, created_at FROM keywords ORDER BY id"
    ).fetchall()


def remove_keyword(conn: sqlite3.Connection, text: str) -> bool:
    cur = conn.execute("DELETE FROM keywords WHERE text = ?", (text.strip(),))
    conn.commit()
    return cur.rowcount > 0


# --- 수집 결과 저장 ---

def save_snapshots(
    conn: sqlite3.Connection,
    keyword_id: int,
    items: list[ProductRank],
    captured_at: str,
) -> None:
    for item in items:
        conn.execute(
            """
            INSERT INTO products (platform, product_id, name, mall_name, url, brand, category)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (platform, product_id) DO UPDATE SET
                name = excluded.name,
                mall_name = excluded.mall_name,
                url = excluded.url,
                brand = excluded.brand,
                category = excluded.category
            """,
            (
                item.platform,
                item.product_id,
                item.name,
                item.mall_name,
                item.url,
                item.brand,
                item.category,
            ),
        )
        product_pk = conn.execute(
            "SELECT id FROM products WHERE platform = ? AND product_id = ?",
            (item.platform, item.product_id),
        ).fetchone()["id"]
        conn.execute(
            """
            INSERT INTO snapshots
                (keyword_id, product_pk, rank, price, review_count, rating, captured_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                keyword_id,
                product_pk,
                item.rank,
                item.price,
                item.review_count,
                item.rating,
                captured_at,
            ),
        )
    conn.commit()


# --- 리포트용 조회 ---

def list_runs(conn: sqlite3.Connection, keyword_id: int) -> list[str]:
    """해당 키워드의 수집 시각 목록 (오래된 순)."""
    rows = conn.execute(
        "SELECT DISTINCT captured_at FROM snapshots WHERE keyword_id = ? "
        "ORDER BY captured_at",
        (keyword_id,),
    ).fetchall()
    return [r["captured_at"] for r in rows]


def snapshots_at(
    conn: sqlite3.Connection, keyword_id: int, captured_at: str
) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT s.rank, s.price, s.review_count, s.rating,
               p.id AS product_pk, p.product_id, p.name, p.mall_name,
               p.url, p.brand, p.category
        FROM snapshots s
        JOIN products p ON p.id = s.product_pk
        WHERE s.keyword_id = ? AND s.captured_at = ?
        ORDER BY s.rank
        """,
        (keyword_id, captured_at),
    ).fetchall()


def history(
    conn: sqlite3.Connection, keyword_id: int, since: str
) -> list[sqlite3.Row]:
    """추이 시트용: 기간 내 모든 스냅샷 (시각, 상품, 순위, 가격)."""
    return conn.execute(
        """
        SELECT s.captured_at, s.rank, s.price, p.id AS product_pk, p.name
        FROM snapshots s
        JOIN products p ON p.id = s.product_pk
        WHERE s.keyword_id = ? AND s.captured_at >= ?
        ORDER BY s.captured_at, s.rank
        """,
        (keyword_id, since),
    ).fetchall()
