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

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS stock_industry (
                stock_code TEXT PRIMARY KEY,
                stock_name TEXT NOT NULL,
                industry TEXT DEFAULT '',
                sector TEXT DEFAULT '',
                updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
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


# ========== 股票行业分类操作 ==========

def save_stock_industry(stock_code: str, stock_name: str, industry: str, sector: str):
    """保存/更新股票行业分类"""
    with get_conn() as conn:
        conn.execute(
            """INSERT OR REPLACE INTO stock_industry (stock_code, stock_name, industry, sector, updated_at)
               VALUES (?, ?, ?, ?, datetime('now', 'localtime'))""",
            (stock_code, stock_name, industry, sector),
        )
        conn.commit()


def get_stock_industry(stock_code: str) -> dict | None:
    """获取单只股票行业分类"""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM stock_industry WHERE stock_code = ?",
            (stock_code,),
        ).fetchone()
    return dict(row) if row else None


def get_stock_codes_without_industry() -> list[str]:
    """获取 fund_holdings 中有但 stock_industry 中没有的股票代码"""
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT DISTINCT fh.stock_code
            FROM fund_holdings fh
            LEFT JOIN stock_industry si ON fh.stock_code = si.stock_code
            WHERE si.stock_code IS NULL
        """).fetchall()
    return [r["stock_code"] for r in rows]


def get_stock_codes_unknown_industry() -> list[str]:
    """获取行业为'未知'或空的股票代码（用于手动重试）"""
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT DISTINCT fh.stock_code
            FROM fund_holdings fh
            JOIN stock_industry si ON fh.stock_code = si.stock_code
            WHERE si.industry = '未知' OR si.industry = ''
        """).fetchall()
    return [r["stock_code"] for r in rows]


def get_overseas_fund_codes(min_ratio: float = 0.5) -> set[str]:
    """
    获取跨境基金代码（海外股票占比 >= min_ratio）
    海外股票判定：非6位纯数字（含字母美股、5位港股）
    """
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT code,
                   COUNT(*) AS total,
                   SUM(CASE WHEN length(stock_code) != 6 OR stock_code GLOB '*[A-Za-z]*'
                       THEN 1 ELSE 0 END) AS overseas
            FROM fund_holdings
            WHERE (code, report_date) IN (
                SELECT code, MAX(report_date) FROM fund_holdings GROUP BY code
            )
            GROUP BY code
            HAVING CAST(overseas AS REAL) / total >= ?
        """, (min_ratio,)).fetchall()
    return {r["code"] for r in rows}


def get_all_stock_industries() -> list[dict]:
    """获取全部股票行业分类"""
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM stock_industry ORDER BY stock_code").fetchall()
    return [dict(r) for r in rows]


# ========== 持仓分析查询 ==========

def get_latest_holdings_all_funds() -> list[dict]:
    """获取所有自选基金最新报告期的全部持仓（含基金名称）"""
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT fh.code, w.name AS fund_name, fh.report_date,
                   fh.stock_code, fh.stock_name, fh.ratio, fh.shares, fh.market_value
            FROM fund_holdings fh
            JOIN watchlist w ON fh.code = w.code
            WHERE (fh.code, fh.report_date) IN (
                SELECT code, MAX(report_date) FROM fund_holdings GROUP BY code
            )
            ORDER BY fh.code, fh.ratio DESC
        """).fetchall()
    return [dict(r) for r in rows]


def get_industry_distribution() -> list[dict]:
    """行业分布：所有基金最新持仓按行业汇总"""
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT
                COALESCE(si.industry, '未知') AS industry,
                SUM(fh.ratio) AS total_ratio,
                COUNT(DISTINCT fh.stock_code) AS stock_count,
                COUNT(DISTINCT fh.code) AS fund_count
            FROM fund_holdings fh
            LEFT JOIN stock_industry si ON fh.stock_code = si.stock_code
            WHERE (fh.code, fh.report_date) IN (
                SELECT code, MAX(report_date) FROM fund_holdings GROUP BY code
            )
            GROUP BY si.industry
            ORDER BY total_ratio DESC
        """).fetchall()
    return [dict(r) for r in rows]


def get_stock_overlap(min_funds: int = 2) -> list[dict]:
    """重仓股重叠：被多只基金共同持有的股票"""
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT
                fh.stock_code,
                fh.stock_name,
                COALESCE(si.industry, '未知') AS industry,
                COUNT(DISTINCT fh.code) AS fund_count,
                GROUP_CONCAT(DISTINCT w.name) AS fund_list,
                SUM(fh.ratio) AS total_ratio
            FROM fund_holdings fh
            LEFT JOIN stock_industry si ON fh.stock_code = si.stock_code
            JOIN watchlist w ON fh.code = w.code
            WHERE (fh.code, fh.report_date) IN (
                SELECT code, MAX(report_date) FROM fund_holdings GROUP BY code
            )
            GROUP BY fh.stock_code
            HAVING fund_count >= ?
            ORDER BY fund_count DESC, total_ratio DESC
        """, (min_funds,)).fetchall()
    return [dict(r) for r in rows]


def get_fund_industry_allocation(code: str) -> list[dict]:
    """单只基金的行业分配"""
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT
                COALESCE(si.industry, '未知') AS industry,
                SUM(fh.ratio) AS total_ratio,
                COUNT(*) AS stock_count
            FROM fund_holdings fh
            LEFT JOIN stock_industry si ON fh.stock_code = si.stock_code
            WHERE fh.code = ?
              AND (fh.code, fh.report_date) IN (
                SELECT code, MAX(report_date) FROM fund_holdings WHERE code = ? GROUP BY code
              )
            GROUP BY si.industry
            ORDER BY total_ratio DESC
        """, (code, code)).fetchall()
    return [dict(r) for r in rows]


def get_concentration_data() -> list[dict]:
    """每只基金的持仓集中度（前3/5/10大占比）"""
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT fh.code, w.name AS fund_name, fh.ratio
            FROM fund_holdings fh
            JOIN watchlist w ON fh.code = w.code
            WHERE (fh.code, fh.report_date) IN (
                SELECT code, MAX(report_date) FROM fund_holdings GROUP BY code
            )
            ORDER BY fh.code, fh.ratio DESC
        """).fetchall()

    # Python 侧计算累积占比
    from collections import OrderedDict
    funds = OrderedDict()
    for r in rows:
        code = r["code"]
        if code not in funds:
            funds[code] = {"fund_name": r["fund_name"], "ratios": []}
        funds[code]["ratios"].append(r["ratio"])

    result = []
    for code, data in funds.items():
        ratios = data["ratios"]
        total = sum(ratios)

        def top_n(n):
            return round(sum(ratios[:n]) / total * 100, 1) if total > 0 else 0

        result.append({
            "code": code,
            "fund_name": data["fund_name"],
            "total_positions": len(ratios),
            "top3_ratio": top_n(3),
            "top5_ratio": top_n(5),
            "top10_ratio": top_n(10),
        })

    return result


def get_holdings_summary_stats() -> dict:
    """持仓分析概览统计"""
    with get_conn() as conn:
        # 总股票数（去重）
        stock_row = conn.execute("""
            SELECT COUNT(DISTINCT stock_code) AS cnt
            FROM fund_holdings
            WHERE (code, report_date) IN (
                SELECT code, MAX(report_date) FROM fund_holdings GROUP BY code
            )
        """).fetchone()
        total_stocks = stock_row["cnt"] if stock_row else 0

        # 总基金数
        fund_row = conn.execute("""
            SELECT COUNT(DISTINCT code) AS cnt FROM fund_holdings
        """).fetchone()
        total_funds = fund_row["cnt"] if fund_row else 0

        # 已分类行业数
        industry_row = conn.execute("""
            SELECT COUNT(DISTINCT si.industry) AS cnt
            FROM fund_holdings fh
            JOIN stock_industry si ON fh.stock_code = si.stock_code
            WHERE si.industry != '' AND si.industry != '未知'
              AND (fh.code, fh.report_date) IN (
                SELECT code, MAX(report_date) FROM fund_holdings GROUP BY code
              )
        """).fetchone()
        industry_covered = industry_row["cnt"] if industry_row else 0

        # 未分类股票数（行业为空或未知）
        unknown_row = conn.execute("""
            SELECT COUNT(DISTINCT fh.stock_code) AS cnt
            FROM fund_holdings fh
            LEFT JOIN stock_industry si ON fh.stock_code = si.stock_code
            WHERE (si.stock_code IS NULL OR si.industry = '' OR si.industry = '未知')
              AND (fh.code, fh.report_date) IN (
                SELECT code, MAX(report_date) FROM fund_holdings GROUP BY code
              )
        """).fetchone()
        unknown_stocks = unknown_row["cnt"] if unknown_row else 0

    return {
        "total_stocks": total_stocks,
        "total_funds": total_funds,
        "industry_covered": industry_covered,
        "unknown_stocks": unknown_stocks,
    }
