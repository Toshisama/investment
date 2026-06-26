"""基金数据追踪工具 - 数据库操作"""

import logging
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta
from config import DB_NAME

logger = logging.getLogger(__name__)


@contextmanager
def get_conn():
    """获取数据库连接（上下文管理器，自动关闭）"""
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def init_db():
    """初始化数据库表"""
    with get_conn() as conn:
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS watchlist (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                fund_type TEXT DEFAULT '',
                added_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS nav_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL,
                date TEXT NOT NULL,
                nav REAL NOT NULL,
                acc_nav REAL,
                daily_return REAL DEFAULT 0,
                UNIQUE(code, date)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS holdings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL,
                amount REAL NOT NULL DEFAULT 0,
                shares REAL DEFAULT 0,
                buy_date TEXT NOT NULL,
                buy_nav REAL DEFAULT 0,
                note TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (code) REFERENCES watchlist(code)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS fund_holdings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL,
                report_date TEXT NOT NULL,
                stock_code TEXT NOT NULL,
                stock_name TEXT NOT NULL,
                ratio REAL DEFAULT 0,
                shares REAL DEFAULT 0,
                market_value REAL DEFAULT 0,
                UNIQUE(code, report_date, stock_code),
                FOREIGN KEY (code) REFERENCES watchlist(code)
            )
        """)

        conn.commit()


# ========== 自选列表操作 ==========

def add_to_watchlist(code: str, name: str, fund_type: str = "") -> bool:
    """添加基金到自选列表"""
    try:
        with get_conn() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO watchlist (code, name, fund_type) VALUES (?, ?, ?)",
                (code, name, fund_type),
            )
            conn.commit()
        return True
    except Exception as e:
        logger.warning("添加自选失败 code=%s: %s", code, e)
        return False


def remove_from_watchlist(code: str):
    """从自选列表移除基金（同时删除持仓和净值数据）"""
    with get_conn() as conn:
        conn.execute("DELETE FROM holdings WHERE code = ?", (code,))
        conn.execute("DELETE FROM nav_history WHERE code = ?", (code,))
        conn.execute("DELETE FROM watchlist WHERE code = ?", (code,))
        conn.commit()


def get_watchlist() -> list[dict]:
    """获取自选列表"""
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT w.code, w.name, w.fund_type, w.added_at
            FROM watchlist w
            ORDER BY w.added_at DESC
        """).fetchall()
    return [dict(r) for r in rows]


def is_in_watchlist(code: str) -> bool:
    """检查基金是否已在自选中"""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT 1 FROM watchlist WHERE code = ?", (code,)
        ).fetchone()
    return row is not None


# ========== 净值历史操作 ==========

def save_nav_batch(code: str, nav_list: list[dict]):
    """批量保存净值数据"""
    with get_conn() as conn:
        conn.executemany(
            """INSERT OR REPLACE INTO nav_history (code, date, nav, acc_nav, daily_return)
               VALUES (?, ?, ?, ?, ?)""",
            [
                (
                    code,
                    item["date"],
                    item["nav"],
                    item.get("acc_nav", 0),
                    item.get("daily_return", 0),
                )
                for item in nav_list
            ],
        )
        conn.commit()


def get_nav_history(code: str, days: int = 30) -> list[dict]:
    """获取基金历史净值（按日期降序，最新在前）"""
    cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT date, nav, acc_nav, daily_return
               FROM nav_history
               WHERE code = ? AND date >= ?
               ORDER BY date DESC""",
            (code, cutoff),
        ).fetchall()
    return [dict(r) for r in rows]


def get_latest_nav_date(code: str) -> str | None:
    """获取某基金最新净值日期"""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT MAX(date) as max_date FROM nav_history WHERE code = ?",
            (code,),
        ).fetchone()
    return row["max_date"] if row else None


# ========== 持仓操作 ==========

def upsert_holding(code: str, amount: float, shares: float,
                   buy_date: str, buy_nav: float, note: str = ""):
    """新增或更新持仓（一个基金只保留一条持仓记录）"""
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT id FROM holdings WHERE code = ?", (code,)
        ).fetchone()
        if existing:
            conn.execute(
                """UPDATE holdings
                   SET amount=?, shares=?, buy_date=?, buy_nav=?, note=?
                   WHERE code=?""",
                (amount, shares, buy_date, buy_nav, note, code),
            )
        else:
            conn.execute(
                """INSERT INTO holdings (code, amount, shares, buy_date, buy_nav, note)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (code, amount, shares, buy_date, buy_nav, note),
            )
        conn.commit()


def delete_holding(code: str):
    """删除持仓记录"""
    with get_conn() as conn:
        conn.execute("DELETE FROM holdings WHERE code = ?", (code,))
        conn.commit()


def get_holding(code: str) -> dict | None:
    """获取单只基金持仓"""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM holdings WHERE code = ?", (code,)
        ).fetchone()
    return dict(row) if row else None


def get_all_holdings() -> list[dict]:
    """获取所有持仓（关联自选列表获取名称）"""
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT h.*, w.name
            FROM holdings h
            JOIN watchlist w ON h.code = w.code
        """).fetchall()
    return [dict(r) for r in rows]


# ========== 基金持仓股票操作 ==========

def save_fund_holdings(code: str, report_date: str, holdings_list: list[dict]):
    """批量保存基金持仓股票（同一报告期先删后插）"""
    with get_conn() as conn:
        # 先删除该基金该报告期的旧数据
        conn.execute(
            "DELETE FROM fund_holdings WHERE code = ? AND report_date = ?",
            (code, report_date),
        )
        # 批量插入
        conn.executemany(
            """INSERT INTO fund_holdings (code, report_date, stock_code, stock_name, ratio, shares, market_value)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            [
                (
                    code,
                    report_date,
                    h["stock_code"],
                    h["stock_name"],
                    h["ratio"],
                    h["shares"],
                    h["market_value"],
                )
                for h in holdings_list
            ],
        )
        conn.commit()


def get_latest_holdings(code: str) -> list[dict]:
    """获取某基金最新一期持仓股票"""
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT stock_code, stock_name, ratio, shares, market_value, report_date
               FROM fund_holdings
               WHERE code = ?
               ORDER BY report_date DESC, ratio DESC
               LIMIT 10""",
            (code,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_holdings_report_date(code: str) -> str | None:
    """获取某基金已存储的最新报告期"""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT MAX(report_date) as max_date FROM fund_holdings WHERE code = ?",
            (code,),
        ).fetchone()
    return row["max_date"] if row else None
