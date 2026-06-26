"""自选列表看板"""

import streamlit as st
import database as db
import fetcher


@st.cache_data(ttl=300, show_spinner=False)
def _cached_fund_realtime(code: str) -> dict | None:
    """缓存实时估值数据，5分钟有效期"""
    return fetcher.fetch_fund_realtime(code)


def _load_watchlist_data() -> tuple[list[dict], list[str]]:
    """加载自选列表并补充实时净值、持仓盈亏和基金持仓股票
    返回: (enriched_list, need_refresh_codes)
    """
    watchlist = db.get_watchlist()
    holdings = {h["code"]: h for h in db.get_all_holdings()}

    enriched = []
    need_refresh = []

    for item in watchlist:
        code = item["code"]
        realtime = _cached_fund_realtime(code)
        if realtime:
            item["latest_nav"] = realtime["nav"]
            item["nav_date"] = realtime["date"]
            item["change_pct"] = realtime["change_pct"]
        else:
            item["latest_nav"] = None
            item["nav_date"] = "-"
            item["change_pct"] = None
            need_refresh.append(code)

        # 计算持仓盈亏
        holding = holdings.get(code)
        item["has_holding"] = holding is not None
        if holding:
            item["buy_nav"] = holding["buy_nav"]
            item["shares"] = holding["shares"]
            item["amount"] = holding["amount"]
            if holding["shares"] > 0 and item["latest_nav"] and item["latest_nav"] > 0:
                current_value = holding["shares"] * item["latest_nav"]
                cost_value = holding["shares"] * holding["buy_nav"]
                item["profit"] = current_value - cost_value
                item["profit_pct"] = (
                    ((item["latest_nav"] - holding["buy_nav"]) / holding["buy_nav"])
                    * 100
                )
            else:
                item["profit"] = None
                item["profit_pct"] = None

        # 加载基金持仓股票
        item["fund_holdings"] = db.get_latest_holdings(code)

        enriched.append(item)

    return enriched, need_refresh


def render():
    st.subheader("📊 自选基金看板")

    watchlist = db.get_watchlist()
    if not watchlist:
        st.info("还没有添加任何基金，请先在「搜索添加」页面搜索基金代码")
        return

    # 操作栏
    col1, col2 = st.columns([3, 1])
    with col1:
        st.caption(f"共 {len(watchlist)} 只自选基金")
    with col2:
        refresh_btn = st.button("🔄 刷新净值", use_container_width=True)

    if refresh_btn:
        with st.spinner("正在刷新所有基金净值..."):
            fresh_count = 0
            for item in watchlist:
                nav_list = fetcher.fetch_fund_nav_history(item["code"])
                if nav_list:
                    db.save_nav_batch(item["code"], nav_list)
                    fresh_count += 1
            # 清除缓存让下次进入看板时重新请求实时数据
            _cached_fund_realtime.clear()
            st.success(f"已刷新 {fresh_count} 只基金净值数据")
        st.rerun()

    # 加载数据
    data, need_refresh = _load_watchlist_data()

    if need_refresh:
        st.info(
            f"{len(need_refresh)} 只基金暂无实时净值数据，请点击「刷新净值」按钮获取"
        )

    # 整体表现汇总
    if data:
        up_count = sum(1 for d in data if d.get("change_pct") is not None and d["change_pct"] > 0)
        down_count = sum(1 for d in data if d.get("change_pct") is not None and d["change_pct"] < 0)
        flat_count = sum(1 for d in data if d.get("change_pct") is not None and d["change_pct"] == 0)
        no_data_count = sum(1 for d in data if d.get("change_pct") is None)
        avg_change = (
            sum(d["change_pct"] for d in data if d.get("change_pct") is not None)
            / sum(1 for d in data if d.get("change_pct") is not None)
            if any(d.get("change_pct") is not None for d in data) else 0
        )
        best = max(
            (d for d in data if d.get("change_pct") is not None),
            key=lambda d: d["change_pct"], default=None,
        )
        worst = min(
            (d for d in data if d.get("change_pct") is not None),
            key=lambda d: d["change_pct"], default=None,
        )
        total_profit = sum(d["profit"] for d in data if d.get("profit") is not None)

        st.write("---")
        st.subheader("📊 整体表现汇总")
        cols = st.columns(5)
        with cols[0]:
            st.metric("自选总数", f"{len(data)} 只")
        with cols[1]:
            st.metric("上涨", f"{up_count} 只", delta=f"{flat_count} 持平" if flat_count else None)
        with cols[2]:
            st.metric("下跌", f"{down_count} 只", delta=f"{no_data_count} 无数据" if no_data_count else None)
        with cols[3]:
            st.metric("平均涨跌", f"{avg_change:+.2f}%")
        with cols[4]:
            st.metric("持仓总盈亏", f"{total_profit:+.2f} 元")
        if best or worst:
            cols2 = st.columns(2)
            with cols2[0]:
                if best:
                    st.caption(f"📈 最佳：**{best['name']}** +{best['change_pct']:.2f}%")
            with cols2[1]:
                if worst:
                    st.caption(f"📉 最差：**{worst['name']}** {worst['change_pct']:.2f}%")

    # 看板
    for item in data:
        with st.container(border=True):
            row1_left, row1_right = st.columns([3, 1])

            with row1_left:
                st.markdown(f"**{item['name']}**  `{item['code']}`")
                if item.get("fund_type"):
                    st.caption(item["fund_type"])

            with row1_right:
                if st.button("🗑️", key=f"del_{item['code']}"):
                    db.remove_from_watchlist(item["code"])
                    st.rerun()

            # 净值信息行
            nav_col, chg_col, date_col = st.columns(3)
            with nav_col:
                nav_val = item["latest_nav"]
                if nav_val:
                    st.metric("最新净值", f"{nav_val:.4f}")
                else:
                    st.caption("净值：-")
            with chg_col:
                chg = item.get("change_pct")
                if chg is not None:
                    st.metric("涨跌幅", f"{chg:+.2f}%")
                else:
                    st.caption("涨跌幅：-")
            with date_col:
                st.caption(f"净值日期：{item.get('nav_date', '-')}")

            # 持仓盈亏行
            if item.get("has_holding") and item.get("profit") is not None:
                profit_col, pct_col = st.columns(2)
                with profit_col:
                    color = "green" if item["profit"] >= 0 else "red"
                    st.markdown(
                        f"持仓收益：<span style='color:{color}'>"
                        f"**{item['profit']:+.2f} 元**</span>",
                        unsafe_allow_html=True,
                    )
                with pct_col:
                    color = "green" if item["profit_pct"] >= 0 else "red"
                    st.markdown(
                        f"收益率：<span style='color:{color}'>"
                        f"**{item['profit_pct']:+.2f}%**</span>",
                        unsafe_allow_html=True,
                    )

            # 基金持仓股票
            fund_holdings = item.get("fund_holdings")
            if fund_holdings:
                report_date = fund_holdings[0].get("report_date", "")
                # 季度标签
                yr, mo = report_date[:4], report_date[5:7]
                q = {"03": "Q1", "06": "Q2", "09": "Q3", "12": "Q4"}.get(mo, "")
                with st.expander(f"📋 持仓股票 ({yr}{q})"):
                    for h in fund_holdings:
                        ratio_color = "#ef4444" if h["ratio"] >= 5 else "#6b7280"
                        st.markdown(
                            f"`{h['stock_code']}` **{h['stock_name']}** "
                            f"<span style='color:{ratio_color};float:right'>"
                            f"**{h['ratio']:.2f}%**</span>",
                            unsafe_allow_html=True,
                        )
            else:
                with st.expander("📋 持仓股票"):
                    st.caption("暂无数据，请在「刷新净值」后等待数据入库")

            # 操作按钮
            btn_col1, btn_col2 = st.columns(2)
            with btn_col1:
                if st.button("📈 走势图", key=f"chart_{item['code']}"):
                    st.session_state["detail_code"] = item["code"]
                    st.session_state["pending_page"] = "走势详情"
                    st.rerun()
            with btn_col2:
                if st.button("💰 持仓", key=f"hold_{item['code']}"):
                    st.session_state["holding_code"] = item["code"]
                    st.session_state["pending_page"] = "持仓管理"
                    st.rerun()
