"""基金数据追踪工具 - 数据抓取"""

import json
import logging
import re
import requests
from config import API, HEADERS

logger = logging.getLogger(__name__)


def _fetch_json(url: str, params: dict = None) -> dict | None:
    """通用 JSON 请求"""
    try:
        resp = requests.get(url, params=params, headers=HEADERS, timeout=10)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        logger.warning("HTTP请求失败 url=%s: %s", url, e)
        return None


def fetch_fund_realtime(code: str) -> dict | None:
    """
    获取基金实时估值（来自天天基金）
    返回: {code, name, nav, valuation, change_pct, date}
    """
    url = API["real_time"].format(code=code)
    try:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        resp.raise_for_status()
        # 解析 JSONP: jsonpgz({...})
        match = re.search(r"jsonpgz\((.+)\)", resp.text)
        if not match:
            logger.warning("JSONP解析失败 code=%s", code)
            return None
        data = json.loads(match.group(1))
        return {
            "code": data.get("fundcode", code),
            "name": data.get("name", ""),
            "nav": float(data.get("dwjz", 0)),          # 最新净值
            "valuation": float(data.get("gsz", 0)),      # 估算净值
            "change_pct": float(data.get("gszzl", 0)),   # 估算涨跌%
            "date": data.get("jzrq", ""),                # 净值日期
        }
    except (ValueError, TypeError) as e:
        logger.warning("解析实时数据失败 code=%s: %s", code, e)
        return None
    except Exception as e:
        logger.warning("获取实时估值失败 code=%s: %s", code, e)
        return None


def fetch_fund_nav_history(code: str, target_records: int = 60) -> list[dict]:
    """
    获取基金历史净值（来自东方财富），默认60条可覆盖约1季度
    API每页约20条，自动翻页直到获取足够记录或无更多数据
    返回: [{date, nav, acc_nav, daily_return}, ...]
    """
    url = API["nav_history"]
    all_records = []
    max_pages = 20  # 最多20页，约400条记录

    for page_index in range(1, max_pages + 1):
        params = {
            "fundCode": code,
            "pageIndex": page_index,
            "pageSize": 30,
            "startDate": "",
            "endDate": "",
        }
        result = _fetch_json(url, params)
        if not result or result.get("ErrCode") != 0:
            break

        records = (result.get("Data") or {}).get("LSJZList", [])
        if not records:
            break

        for item in records:
            try:
                all_records.append({
                    "date": item.get("FSRQ", ""),
                    "nav": float(item.get("DWJZ", 0)),
                    "acc_nav": float(item.get("LJJZ", 0)),
                    "daily_return": float(item.get("JZZZL", 0)),
                })
            except (ValueError, TypeError):
                continue

        if len(all_records) >= target_records:
            break

    return all_records


def fetch_fund_holdings(code: str) -> dict | None:
    """
    获取基金最新持仓（前10大重仓股），从当前季度倒序尝试直到找到有数据的报告
    返回: {'report_date': '2026-03-31', 'holdings': [{stock_code, stock_name, ratio, shares, market_value}]}
    """
    from datetime import datetime

    url = API["fund_holdings"]
    now = datetime.now()
    # 季度末月份及对应最后一天
    quarter_months = [(12, 31), (9, 30), (6, 30), (3, 31)]

    for year in (now.year, now.year - 1):
        for month, day in quarter_months:
            if year == now.year and month > now.month:
                continue

            params = {
                "type": "jjcc",
                "code": code,
                "topline": "10",
                "year": str(year),
                "month": str(month),
            }
            try:
                resp = requests.get(url, params=params, headers=HEADERS, timeout=10)
                resp.raise_for_status()
            except Exception as e:
                logger.warning("获取持仓失败 code=%s year=%s month=%s: %s", code, year, month, e)
                continue

            # 响应格式: var apidata={ content:"<html>...", arryear:[...], curyear:2026 };
            # 先提取 content 中的 HTML
            match = re.search(r'content:"(.*?)",arryear:', resp.text, re.DOTALL)
            if not match:
                continue

            html = match.group(1).replace('\\"', '"')  # 反转义双引号

            # 解析表格中的持仓行：找 tbody 中的 tr
            tbody_match = re.search(r"<tbody>(.*?)</tbody>", html, re.DOTALL)
            if not tbody_match:
                continue

            rows = re.findall(r"<tr>(.*?)</tr>", tbody_match.group(1), re.DOTALL)
            holdings = []

            for row in rows:
                cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.DOTALL)
                if len(cells) < 9:
                    continue
                # 清理内容：去掉 HTML 标签和空白
                clean = [re.sub(r"<[^>]+>", "", c).strip() for c in cells]
                # clean[0]=序号, [1]=股票代码, [2]=股票名称, [6]=占净值比例, [7]=持股数, [8]=持仓市值
                if not clean[0].isdigit():
                    continue
                try:
                    holdings.append({
                        "stock_code": clean[1],
                        "stock_name": clean[2],
                        "ratio": float(clean[6].replace("%", "").strip()) if clean[6] else 0,
                        "shares": float(clean[7].replace(",", "").strip()) if clean[7] else 0,
                        "market_value": float(clean[8].replace(",", "").strip()) if clean[8] else 0,
                    })
                except (ValueError, IndexError):
                    continue

            if holdings:
                return {
                    "report_date": f"{year}-{month:02d}-{day:02d}",
                    "holdings": holdings,
                }

    return None


def fetch_fund_info(code: str) -> dict | None:
    """
    获取基金基本信息：先尝试实时接口，失败则从历史净值接口推断
    返回: {code, name, fund_type}
    """
    # 优先用实时接口
    realtime = fetch_fund_realtime(code)
    if realtime and realtime.get("name"):
        return {
            "code": code,
            "name": realtime["name"],
            "fund_type": "",  # 实时接口不返回类型
        }
    # 降级：通过历史净值接口验证基金是否存在
    nav_list = fetch_fund_nav_history(code, target_records=1)
    if nav_list:
        return {
            "code": code,
            "name": f"基金{code}",
            "fund_type": "",
        }
    return None
