"""QDII 溢价监控 - 实时估值 vs 最新净值偏离"""

import streamlit as st
import database as db
import fetcher


def render():
    st.subheader("🌍 QDII 溢价监控")

    # 筛选跨境基金：名称含 QDII 或持仓海外股票占比 >= 50%
    watchlist = db.get_watchlist()
    overseas_codes = db.get_overseas_fund_codes(min_ratio=0.5)
    qdii_funds = [
        f for f in watchlist
        if "QDII" in f["name"].upper() or f["code"] in overseas_codes
    ]
    if not qdii_funds:
        st.info("暂无跨境基金，请在「搜索添加」页面添加 QDII 或含海外持仓的基金")
        return

    st.caption(
        "跨境基金（QDII + 海外持仓 >50%）因投资海外市场，净值发布有 T+1~T+2 延迟。"
        "实时估值为天天基金根据持仓推算，与实际净值可能存在偏差，仅供参考。"
    )

    # 获取实时数据
    items = []
    for fund in qdii_funds:
        code = fund["code"]
        realtime = fetcher.fetch_fund_realtime(code)
        if realtime and realtime.get("nav", 0) > 0:
            nav = realtime["nav"]
            valuation = realtime.get("valuation", nav)
            premium = ((valuation - nav) / nav) * 100
            items.append({
                "code": code,
                "name": fund["name"],
                "nav": nav,
                "valuation": valuation,
                "premium": premium,
                "change_pct": realtime.get("change_pct", 0),
                "date": realtime.get("date", ""),
            })

    if not items:
        st.warning("暂无法获取 QDII 基金实时数据，请稍后重试")
        return

    # 概览统计
    st.write("---")
    avg_premium = sum(i["premium"] for i in items) / len(items)
    max_premium = max(items, key=lambda x: abs(x["premium"]))

    cols = st.columns(3)
    with cols[0]:
        st.metric("跨境基金", f"{len(items)} 只")
    with cols[1]:
        st.metric("平均偏离", f"{avg_premium:+.2f}%")
    with cols[2]:
        st.metric("最大偏离", f"{max_premium['premium']:+.2f}%",
                  delta=max_premium["name"][:8])

    # 每只基金卡片
    st.write("---")
    for item in items:
        premium = item["premium"]
        if premium > 2:
            color = "#ef4444"
            label = "📈 高溢价"
        elif premium < -2:
            color = "#16a34a"
            label = "📉 折价"
        else:
            color = "#6b7280"
            label = "➖ 正常"

        with st.container(border=True):
            c1, c2 = st.columns([3, 1])
            with c1:
                st.markdown(f"**{item['name']}**  `{item['code']}`")
            with c2:
                st.markdown(
                    f"<span style='color:{color};font-weight:bold;font-size:1.1em;'>{label}</span>",
                    unsafe_allow_html=True,
                )

            cols = st.columns(4)
            with cols[0]:
                st.metric("最新净值", f"{item['nav']:.4f}")
            with cols[1]:
                st.metric("实时估值", f"{item['valuation']:.4f}")
            with cols[2]:
                st.metric("估值偏离", f"{premium:+.2f}%")
            with cols[3]:
                st.metric("今日涨跌", f"{item['change_pct']:+.2f}%")
            st.caption(f"净值日期：{item['date']}")

    st.divider()
    st.caption(
        "数据来源：天天基金。估值偏离 = (实时估值 - 最新净值) / 最新净值 × 100%。"
        "仅用于个人参考，不构成投资建议。"
    )
