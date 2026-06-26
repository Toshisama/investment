"""基金持仓变动检测脚本

每天运行一次，检查自选基金的持仓股票是否有变动，有变动时发邮件通知。
配合 cron / 任务计划程序使用：

  # Linux/Mac crontab（每天早9点）:
  0 9 * * * cd /path/to/stock_investment && python check_holdings.py

  # Windows 任务计划程序:
  程序: python, 参数: check_holdings.py, 起始于: d:/AICoding/stock_investment
"""

import logging
import smtplib
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

import config
import database as db
import fetcher

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def send_email(subject: str, html_content: str) -> bool:
    """发送邮件通知，返回是否成功"""
    if not all([config.SMTP_HOST, config.SMTP_USER, config.SMTP_PASS, config.NOTIFY_EMAIL]):
        logger.warning("SMTP 配置不完整，跳过邮件发送")
        return False

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = config.SMTP_USER
    msg["To"] = config.NOTIFY_EMAIL
    msg.attach(MIMEText(html_content, "html", "utf-8"))

    try:
        with smtplib.SMTP_SSL(config.SMTP_HOST, config.SMTP_PORT, timeout=15) as server:
            server.login(config.SMTP_USER, config.SMTP_PASS)
            server.sendmail(config.SMTP_USER, config.NOTIFY_EMAIL, msg.as_string())
        logger.info("邮件发送成功: %s", subject)
        return True
    except Exception as e:
        logger.error("邮件发送失败: %s", e)
        return False


def compare_holdings(old_list: list[dict], new_list: list[dict]) -> dict | None:
    """比较新旧持仓，返回差异；无显著变化返回 None"""
    old_map = {h["stock_code"]: h for h in old_list}
    new_map = {h["stock_code"]: h for h in new_list}

    changes = {
        "added": [],         # 新增股票
        "removed": [],       # 移除股票
        "ratio_changed": [], # 比例变化超过2%
    }

    for code, h in new_map.items():
        if code not in old_map:
            changes["added"].append(h)
        else:
            diff = abs(h["ratio"] - old_map[code]["ratio"])
            if diff > 2.0:
                changes["ratio_changed"].append({
                    **h,
                    "old_ratio": old_map[code]["ratio"],
                    "change": h["ratio"] - old_map[code]["ratio"],
                })

    for code, h in old_map.items():
        if code not in new_map:
            changes["removed"].append(h)

    if changes["added"] or changes["removed"] or changes["ratio_changed"]:
        return changes
    return None


def build_email_body(fund_name: str, fund_code: str, report_date: str,
                     changes: dict) -> str:
    """组装 HTML 邮件内容"""
    yr, mo = report_date[:4], report_date[5:7]
    q_map = {"03": "Q1", "06": "Q2", "09": "Q3", "12": "Q4"}
    quarter = f"{yr}{q_map.get(mo, '')}"

    rows = []
    rows.append(f"<h3>📊 {fund_name}（{fund_code}）{quarter} 持仓变动</h3>")
    rows.append(f"<p>报告期：{report_date}</p>")
    rows.append("<table border='1' cellpadding='6' cellspacing='0' "
                 "style='border-collapse:collapse;width:100%'>")
    rows.append("<tr style='background:#f0f0f0'>"
                 "<th>变动类型</th><th>股票</th><th>代码</th>"
                 "<th>新比例</th><th>旧比例</th><th>变化</th></tr>")

    for h in changes["added"]:
        rows.append(
            f"<tr><td style='color:green'>🟢 新增</td>"
            f"<td>{h['stock_name']}</td><td>{h['stock_code']}</td>"
            f"<td>{h['ratio']:.2f}%</td><td>-</td><td>-</td></tr>"
        )

    for h in changes["removed"]:
        rows.append(
            f"<tr><td style='color:red'>🔴 移除</td>"
            f"<td>{h['stock_name']}</td><td>{h['stock_code']}</td>"
            f"<td>-</td><td>{h['ratio']:.2f}%</td><td>-</td></tr>"
        )

    for h in changes["ratio_changed"]:
        direction = "↑" if h["change"] > 0 else "↓"
        color = "green" if h["change"] > 0 else "red"
        rows.append(
            f"<tr><td style='color:{color}'>{direction} 比例变化</td>"
            f"<td>{h['stock_name']}</td><td>{h['stock_code']}</td>"
            f"<td>{h['ratio']:.2f}%</td><td>{h['old_ratio']:.2f}%</td>"
            f"<td>{h['change']:+.2f}%</td></tr>"
        )

    rows.append("</table>")
    return "\n".join(rows)


def check_all_funds() -> dict[str, list]:
    """检查所有自选基金持仓变动

    返回: {fund_code: {'fund_name': ..., 'report_date': ..., 'changes': ...}}
    """
    db.init_db()
    watchlist = db.get_watchlist()
    logger.info("开始检查 %d 只基金持仓变动", len(watchlist))

    all_changes = {}

    for item in watchlist:
        code = item["code"]
        name = item["name"]

        # 获取最新持仓
        try:
            result = fetcher.fetch_fund_holdings(code)
        except Exception as e:
            logger.warning("获取持仓失败 %s %s: %s", code, name, e)
            continue

        if not result:
            logger.info("%s %s: 暂无持仓数据", code, name)
            continue

        new_report_date = result["report_date"]
        new_holdings = result["holdings"]
        old_report_date = db.get_holdings_report_date(code)

        # 首次获取：直接保存，不做比较
        if not old_report_date:
            logger.info("%s %s: 首次获取持仓 (%s)，已保存",
                        code, name, new_report_date)
            db.save_fund_holdings(code, new_report_date, new_holdings)
            continue

        # 同一报告期：无变化
        if new_report_date == old_report_date:
            logger.info("%s %s: 报告期 %s 无变化",
                        code, name, new_report_date)
            continue

        # 新报告期：比较持仓变化
        old_holdings = db.get_latest_holdings(code)
        changes = compare_holdings(old_holdings, new_holdings)

        # 保存新数据
        db.save_fund_holdings(code, new_report_date, new_holdings)

        if changes:
            logger.info("%s %s: 检测到变动（%s → %s）新增%d 移除%d 比例变化%d",
                        code, name, old_report_date, new_report_date,
                        len(changes["added"]),
                        len(changes["removed"]),
                        len(changes["ratio_changed"]))
            all_changes[code] = {
                "fund_name": name,
                "report_date": new_report_date,
                "changes": changes,
            }
        else:
            logger.info("%s %s: 报告期更新（%s → %s）但持仓无显著变化",
                        code, name, old_report_date, new_report_date)

    return all_changes


def main():
    """主入口"""
    logger.info("========== 基金持仓变动检查 ==========")
    all_changes = check_all_funds()

    if not all_changes:
        logger.info("未检测到持仓变动，不发送通知")
        return

    # 组装邮件
    body_parts = []
    for code, info in all_changes.items():
        body_part = build_email_body(
            info["fund_name"], code,
            info["report_date"], info["changes"],
        )
        body_parts.append(body_part)

    # 基金数
    n = len(all_changes)
    subject = f"基金持仓变动提醒 - {n}只基金 - {datetime.now().strftime('%m月%d日')}"
    full_body = "<br><hr><br>".join(body_parts)

    send_email(subject, full_body)


if __name__ == "__main__":
    main()
