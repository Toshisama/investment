"""数据库操作：建表、增删查、统计"""

import sqlite3
from config import DB_NAME

def _connect():
    """获取数据库连接"""
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row  # 让查询结果可以用列名访问
    return conn

def init_db():
    """初始化数据库表"""
    conn = _connect()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS records (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            amount   REAL    NOT NULL,
            category TEXT    NOT NULL,
            date     TEXT    NOT NULL,
            note     TEXT    DEFAULT ''
        )
    """)
    conn.commit()
    conn.close()

def add_record(amount, category, date, note):
    """插入一条账目"""
    conn = _connect()
    conn.execute(
        "INSERT INTO records (amount, category, date, note) VALUES (?, ?, ?, ?)",
        (amount, category, date, note)
    )
    conn.commit()
    conn.close()

def get_records(month=None, category=None):
    """
    查询账目列表
    - month: YYYY-MM 格式，None 表示全部
    - category: None 或 "全部" 表示不过滤分类
    """
    conn = _connect()
    sql = "SELECT * FROM records WHERE 1=1"
    params = []

    if month:
        sql += " AND strftime('%Y-%m', date) = ?"
        params.append(month)

    if category and category != "全部":
        sql += " AND category = ?"
        params.append(category)

    sql += " ORDER BY date DESC, id DESC"
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def delete_record(record_id):
    """按 ID 删除账目，返回是否删除成功"""
    conn = _connect()
    cursor = conn.execute("DELETE FROM records WHERE id = ?", (record_id,))
    conn.commit()
    deleted = cursor.rowcount > 0
    conn.close()
    return deleted

def get_months():
    """获取所有有数据的月份（YYYY-MM），倒序"""
    conn = _connect()
    rows = conn.execute(
        "SELECT DISTINCT strftime('%Y-%m', date) AS month FROM records ORDER BY month DESC"
    ).fetchall()
    conn.close()
    return [r["month"] for r in rows]

def get_stats(month=None):
    """
    按分类汇总统计
    - month: YYYY-MM 格式，None 表示全部
    返回列表，每项: {category, total, count}
    """
    conn = _connect()
    sql = "SELECT category, SUM(amount) AS total, COUNT(*) AS count FROM records WHERE 1=1"
    params = []

    if month:
        sql += " AND strftime('%Y-%m', date) = ?"
        params.append(month)

    sql += " GROUP BY category ORDER BY total DESC"
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]
