"""持仓分析 - 行业分布、重仓股重叠、集中度分析"""

import time

import streamlit as st
import database as db
import fetcher
import plotly.graph_objects as go


def _batch_fetch_industries(codes: list[str], delay: float = 0.4):
    """批量获取行业分类，连续失败过多时提前终止，返回 (ok, fail, skipped) 计数"""
    total = len(codes)
    status = st.status(f"正在获取 {total} 只股票的行业分类...", expanded=True)
    progress = st.progress(0)
    ok = 0
    fail = 0
    consecutive_fail = 0
    skipped = 0
    max_consecutive = 5  # 连续失败阈值，触发提前终止

    for i, code in enumerate(codes):
        result = fetcher.fetch_stock_industry(code)
        if result:
            db.save_stock_industry(
                result["stock_code"],
                result["stock_name"],
                result["industry"],
                result["sector"],
            )
            ok += 1
            consecutive_fail = 0
        else:
            # API 完全失败，缓存为"未知"避免重复请求
            db.save_stock_industry(code, "", "未知", "")
            fail += 1
            consecutive_fail += 1

        progress.progress((i + 1) / total)

        # 连续失败达到阈值 → 剩余全部标记为未知，提前退出
        if consecutive_fail >= max_consecutive and i + 1 < total:
            skipped = total - i - 1
            for remaining_code in codes[i + 1:]:
                db.save_stock_industry(remaining_code, "", "未知", "")
            progress.progress(1.0)
            break

        time.sleep(delay)

    progress.empty()
    msg = f"行业数据获取完成：{ok} 只成功，{fail} 只失败"
    if skipped:
        msg += f"，{skipped} 只因连续失败提前跳过"
    status.update(label=msg, state="complete")
    return ok, fail


def _auto_load_industries():
    """首次加载：拉取所有缺失的行业数据"""
    missing = db.get_stock_codes_without_industry()
    if missing:
        _batch_fetch_industries(missing, delay=0.4)


def _render_retry_section():
    """渲染重试区域：有未知股票时显示重试按钮"""
    unknown = db.get_stock_codes_unknown_industry()
    if not unknown:
        return

    st.write("---")
    with st.container(border=True):
        cols = st.columns([3, 1])
        with cols[0]:
            st.caption(f"有 {len(unknown)} 只股票行业分类暂未获取，可稍后重试")
        with cols[1]:
            if st.button("🔄 重试获取", key="retry_industry", use_container_width=True):
                _batch_fetch_industries(unknown, delay=0.6)
                st.rerun()


def _render_industry_distribution():
    """行业分布饼图 + 明细表格"""
    data = db.get_industry_distribution()
    if not data:
        st.info("暂无行业分布数据")
        return

    col_left, col_right = st.columns([5, 4])

    with col_left:
        # 饼图
        labels = [d["industry"] for d in data]
        values = [d["total_ratio"] for d in data]

        fig = go.Figure()
        fig.add_trace(go.Pie(
            labels=labels,
            values=values,
            textinfo="label+percent",
            textposition="inside",
            hole=0.3,
            marker=dict(colors=None, line=dict(color="#fff", width=1)),
        ))
        fig.update_layout(
            height=420,
            margin=dict(l=10, r=10, t=10, b=10),
            showlegend=False,
        )
        st.plotly_chart(fig, use_container_width=True)

    with col_right:
        # 明细表格
        total_ratio = sum(d["total_ratio"] for d in data)
        rows = []
        for d in data:
            pct = (d["total_ratio"] / total_ratio * 100) if total_ratio > 0 else 0
            rows.append({
                "行业": d["industry"],
                "占比": f"{pct:.1f}%",
                "股票数": d["stock_count"],
                "基金数": d["fund_count"],
            })
        st.dataframe(
            rows,
            use_container_width=True,
            hide_index=True,
            column_config={
                "行业": st.column_config.TextColumn(width="medium"),
                "占比": st.column_config.TextColumn(width="small"),
                "股票数": st.column_config.NumberColumn(width="small"),
                "基金数": st.column_config.NumberColumn(width="small"),
            },
        )

    with st.expander("📖 数据说明"):
        st.caption(
            "行业分类基于东方财富申万二级行业（f127）。"
            "占比 = 该行业所有股票占各基金净值比例之和，归一化后展示。"
        )


def _render_stock_overlap():
    """重仓股重叠分析"""
    data = db.get_stock_overlap(min_funds=2)
    if not data:
        st.info("暂无重叠数据：至少需要 2 只基金持有同一只股票")
        return

    st.caption(f"共 {len(data)} 只股票被 2 只及以上基金共同持有")

    # 构建展开详情
    for d in data:
        fund_list = d["fund_list"].split(",") if d["fund_list"] else []
        with st.expander(
            f"`{d['stock_code']}` **{d['stock_name']}** · {d['industry']} · "
            f"{d['fund_count']} 只基金持有 · 合计占比 {d['total_ratio']:.1f}%"
        ):
            st.caption(f"持有基金：{'、'.join(fund_list)}")


def _render_fund_allocation():
    """单只基金行业配置"""
    holdings = db.get_latest_holdings_all_funds()
    if not holdings:
        st.info("暂无基金持仓数据")
        return

    # 构建基金代码 → 名称映射
    fund_map = {}
    for h in holdings:
        if h["code"] not in fund_map:
            fund_map[h["code"]] = h["fund_name"]

    options = [f"{code} {name}" for code, name in fund_map.items()]
    selected = st.selectbox("选择基金", options, key="fund_allocation_select")
    code = selected.split(" ")[0]

    data = db.get_fund_industry_allocation(code)
    if not data:
        st.info(f"该基金暂无行业分类数据")
        return

    col_left, col_right = st.columns([1, 1])

    with col_left:
        labels = [d["industry"] for d in data]
        values = [d["total_ratio"] for d in data]

        fig = go.Figure()
        fig.add_trace(go.Pie(
            labels=labels,
            values=values,
            textinfo="label+percent",
            textposition="inside",
            hole=0.35,
            marker=dict(line=dict(color="#fff", width=1)),
        ))
        fig.update_layout(
            height=350,
            margin=dict(l=10, r=10, t=10, b=10),
            showlegend=False,
        )
        st.plotly_chart(fig, use_container_width=True)

    with col_right:
        total_ratio = sum(d["total_ratio"] for d in data)
        rows = []
        for d in data:
            pct = (d["total_ratio"] / total_ratio * 100) if total_ratio > 0 else 0
            rows.append({
                "行业": d["industry"],
                "占比": f"{pct:.1f}%",
                "股票数": d["stock_count"],
            })
        st.dataframe(rows, use_container_width=True, hide_index=True)


def _render_concentration():
    """集中度分析"""
    data = db.get_concentration_data()
    if not data:
        st.info("暂无集中度数据")
        return

    top_n = st.radio(
        "显示维度", ["前3大", "前5大", "前10大"],
        horizontal=True,
        key="concentration_radio",
    )

    n_map = {"前3大": "top3_ratio", "前5大": "top5_ratio", "前10大": "top10_ratio"}
    key = n_map[top_n]
    labels_n = {"前3大": 3, "前5大": 5, "前10大": 10}
    n_label = labels_n[top_n]

    # 按占比降序排列
    sorted_data = sorted(data, key=lambda x: x[key], reverse=True)
    fund_names = [f"{d['fund_name']}" for d in sorted_data]
    values = [d[key] for d in sorted_data]

    # 柱状图
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=values,
        y=fund_names,
        orientation="h",
        marker=dict(color=values, colorscale="RdBu", colorbar=dict(title="占比%")),
        text=[f"{v:.1f}%" for v in values],
        textposition="outside",
        hovertemplate="%{y}: %{x:.1f}%<extra></extra>",
    ))
    fig.update_layout(
        height=max(250, len(sorted_data) * 35),
        margin=dict(l=10, r=40, t=10, b=10),
        xaxis_title=f"前{n_label}大持仓占比 (%)",
        showlegend=False,
    )
    st.plotly_chart(fig, use_container_width=True)

    # 表格
    with st.expander("📋 查看明细数据"):
        rows = []
        for d in sorted_data:
            rows.append({
                "基金": d["fund_name"],
                "持仓数": d["total_positions"],
                "前3占比": f"{d['top3_ratio']:.1f}%",
                "前5占比": f"{d['top5_ratio']:.1f}%",
                "前10占比": f"{d['top10_ratio']:.1f}%",
            })
        st.dataframe(rows, use_container_width=True, hide_index=True)


def render():
    st.subheader("📊 持仓分析")

    # 检查是否有持仓数据
    stats = db.get_holdings_summary_stats()
    if stats["total_funds"] == 0:
        st.info("暂无基金持仓数据。请先在「自选看板」页面刷新基金净值以获取持仓信息。")
        if st.button("前往自选看板"):
            st.session_state["pending_page"] = "自选看板"
            st.rerun()
        return

    # 自动加载缺失的行业数据
    _auto_load_industries()

    # 刷新统计（行业加载后可能有变化）
    stats = db.get_holdings_summary_stats()

    # 概览统计行
    st.write("---")
    cols = st.columns(4)
    with cols[0]:
        st.metric("覆盖股票", f"{stats['total_stocks']} 只")
    with cols[1]:
        st.metric("覆盖基金", f"{stats['total_funds']} 只")
    with cols[2]:
        st.metric("行业分类数", f"{stats['industry_covered']} 个")
    with cols[3]:
        unknown = stats.get("unknown_stocks", 0)
        st.metric("未分类股票", f"{unknown} 只" if unknown > 0 else "✓ 全部已分类")

    # 重试区域
    _render_retry_section()

    # 1. 行业分布
    st.write("---")
    with st.container(border=True):
        st.subheader("1. 行业分布")
        _render_industry_distribution()

    # 2. 重仓股重叠
    st.write("---")
    with st.container(border=True):
        st.subheader("2. 重仓股重叠分析")
        _render_stock_overlap()

    # 3. 基金行业配置
    st.write("---")
    with st.container(border=True):
        st.subheader("3. 基金行业配置")
        _render_fund_allocation()

    # 4. 集中度分析
    st.write("---")
    with st.container(border=True):
        st.subheader("4. 集中度分析")
        _render_concentration()

    # 底部说明
    st.divider()
    st.caption(
        "数据来源：天天基金 / 东方财富。"
        "行业分类基于东方财富申万二级行业（f127），港股和美股部分股票可能缺失行业数据。"
        "数据仅用于个人参考，不构成投资建议。"
    )
