"""分类统计页面"""

import streamlit as st
import pandas as pd
from config import CATEGORIES
from database import get_months, get_stats


def render():
    st.header("分类统计")

    # --- 月份筛选 ---
    months = get_months()
    selected_month = st.selectbox("月份", ["全部"] + months)

    # --- 查询统计数据 ---
    month_param = None if selected_month == "全部" else selected_month
    stats = get_stats(month=month_param)

    if not stats:
        st.info("暂无数据")
        return

    # --- 构建完整分类表（包含金额为 0 的分类） ---
    df = pd.DataFrame(stats)
    # 确保所有预设分类都有行
    for cat in CATEGORIES:
        if cat not in df["category"].values:
            df = pd.concat([df, pd.DataFrame([{"category": cat, "total": 0, "count": 0}])], ignore_index=True)

    grand_total = df["total"].sum()
    df["占比"] = df["total"].apply(lambda x: f"{x / grand_total * 100:.1f}%" if grand_total > 0 else "0%")
    df.rename(columns={
        "category": "分类", "total": "合计金额", "count": "笔数"
    }, inplace=True)
    df = df.sort_values("合计金额", ascending=False).reset_index(drop=True)

    # --- 柱状图 ---
    chart_data = df.set_index("分类")["合计金额"]
    st.bar_chart(chart_data)

    # --- 统计表 ---
    st.subheader("统计明细")
    st.dataframe(df, use_container_width=True, hide_index=True)
