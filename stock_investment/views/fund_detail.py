"""基金净值走势图"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from datetime import datetime, timedelta
import database as db
import fetcher
from config import CHART_PERIODS


def _calc_max_drawdown(nav_series) -> float:
    """最大回撤（负数百分比）"""
    cum_max = nav_series.cummax()
    drawdown = (nav_series - cum_max) / cum_max
    return float(drawdown.min() * 100)


def _calc_annual_return(nav_series, dates) -> float:
    """年化收益率（百分比）"""
    total = nav_series.iloc[-1] / nav_series.iloc[0] - 1
    years = (dates.iloc[-1] - dates.iloc[0]).days / 365.25
    if years <= 0:
        return 0.0
    return float(((1 + total) ** (1 / years) - 1) * 100)


def _calc_annual_volatility(daily_return_series) -> float:
    """年化波动率（百分比），假设252个交易日"""
    returns = daily_return_series / 100
    return float(returns.std() * (252 ** 0.5) * 100)


def _calc_sharpe(annual_return: float, annual_volatility: float, risk_free: float = 0.02) -> float:
    """夏普比率"""
    if annual_volatility == 0:
        return 0.0
    return (annual_return / 100 - risk_free) / (annual_volatility / 100)


def render():
    st.subheader("📈 净值走势图")

    code = st.session_state.get("detail_code")
    if not code:
        st.info("请从自选列表点「走势图」进入")
        return

    # 基金信息
    watchlist = db.get_watchlist()
    fund_info = next((f for f in watchlist if f["code"] == code), None)
    if fund_info:
        st.caption(f"**{fund_info['name']}**  `{code}`")
    else:
        st.caption(f"基金代码：`{code}`")

    # 时间范围选择
    period = st.selectbox(
        "时间范围",
        list(CHART_PERIODS.keys()),
        index=0,
    )
    days = CHART_PERIODS[period]

    # 获取数据，按需补充
    nav_data = db.get_nav_history(code, days=days)

    # 检查最早净值日期是否覆盖所选周期，不足则从API补充
    if nav_data:
        oldest_date = min(r["date"] for r in nav_data)
        cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        if oldest_date > cutoff:
            nav_list = fetcher.fetch_fund_nav_history(code, target_records=300)
            if nav_list:
                db.save_nav_batch(code, nav_list)
                nav_data = db.get_nav_history(code, days=days)
    else:
        nav_list = fetcher.fetch_fund_nav_history(code)
        if nav_list:
            db.save_nav_batch(code, nav_list)
            nav_data = db.get_nav_history(code, days=days)

    if not nav_data:
        st.warning("暂无净值数据，请先刷新")
        return

    # 按日期升序排列（画图用，不修改原列表）
    sorted_data = sorted(nav_data, key=lambda x: x["date"])

    df = pd.DataFrame(sorted_data)
    df["date"] = pd.to_datetime(df["date"])

    # 净值走势图
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["nav"],
            mode="lines+markers",
            name="单位净值",
            line=dict(color="#2563eb", width=2),
            marker=dict(size=4),
            hovertemplate="%{x|%Y-%m-%d}<br>净值：%{y:.4f}<extra></extra>",
        )
    )

    # 标注最高点和最低点
    max_nav = df.loc[df["nav"].idxmax()]
    min_nav = df.loc[df["nav"].idxmin()]
    fig.add_trace(
        go.Scatter(
            x=[max_nav["date"]],
            y=[max_nav["nav"]],
            mode="markers+text",
            name="最高",
            marker=dict(color="red", size=10, symbol="triangle-down"),
            text=[f"最高 {max_nav['nav']:.4f}"],
            textposition="top center",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=[min_nav["date"]],
            y=[min_nav["nav"]],
            mode="markers+text",
            name="最低",
            marker=dict(color="green", size=10, symbol="triangle-up"),
            text=[f"最低 {min_nav['nav']:.4f}"],
            textposition="bottom center",
        )
    )

    fig.update_layout(
        title=f"净值走势（{period}）",
        xaxis_title="日期",
        yaxis_title="单位净值（元）",
        hovermode="x unified",
        height=400,
        margin=dict(l=20, r=20, t=40, b=20),
    )
    st.plotly_chart(fig, use_container_width=True)

    # 涨跌幅柱状图
    st.write("---")
    st.subheader("每日涨跌幅")

    df["color"] = df["daily_return"].apply(lambda x: "red" if x >= 0 else "green")
    fig2 = go.Figure()
    fig2.add_trace(
        go.Bar(
            x=df["date"],
            y=df["daily_return"],
            marker_color=df["color"],
            hovertemplate="%{x|%Y-%m-%d}<br>涨跌：%{y:+.2f}%<extra></extra>",
        )
    )
    fig2.update_layout(
        xaxis_title="日期",
        yaxis_title="涨跌幅（%）",
        height=250,
        margin=dict(l=20, r=20, t=20, b=20),
        showlegend=False,
    )
    st.plotly_chart(fig2, use_container_width=True)

    # 统计摘要
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("区间最高", f"{df['nav'].max():.4f}")
    with col2:
        st.metric("区间最低", f"{df['nav'].min():.4f}")
    with col3:
        st.metric("最新净值", f"{df['nav'].iloc[-1]:.4f}")
    with col4:
        first, last = df["nav"].iloc[0], df["nav"].iloc[-1]
        change = ((last - first) / first) * 100
        st.metric(f"{period}涨跌", f"{change:+.2f}%")

    # 风险指标
    if len(df) >= 5:
        st.write("---")
        st.subheader("📉 风险指标")

        max_dd = _calc_max_drawdown(df["nav"])
        ann_ret = _calc_annual_return(df["nav"], df["date"])
        ann_vol = _calc_annual_volatility(df["daily_return"])
        sharpe = _calc_sharpe(ann_ret, ann_vol)

        dd_risk = "低风险" if abs(max_dd) < 10 else ("中风险" if abs(max_dd) < 20 else "高风险")
        sharpe_level = "优秀" if sharpe > 1 else ("良好" if sharpe > 0.5 else "一般")

        cols = st.columns(4)
        with cols[0]:
            st.metric("年化收益率", f"{ann_ret:+.2f}%")
        with cols[1]:
            st.metric("年化波动率", f"{ann_vol:.2f}%")
        with cols[2]:
            st.metric("最大回撤", f"{max_dd:.2f}%", delta=dd_risk)
        with cols[3]:
            st.metric("夏普比率", f"{sharpe:.2f}", delta=sharpe_level)

        if days < 90:
            st.caption("⚠️ 基于较短期间计算，年化指标仅供参考")
    else:
        st.info("数据不足（需至少 5 个交易日），无法计算风险指标")

    # 返回
    if st.button("← 返回自选列表"):
        del st.session_state["detail_code"]
        st.session_state["pending_nav"] = True
        st.rerun()
