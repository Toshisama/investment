"""查看/删除账目页面"""

import streamlit as st
import pandas as pd
from config import CATEGORIES
from database import get_records, get_months, delete_record


def render():
    st.header("查看列表")

    # --- 筛选区 ---
    months = get_months()

    col1, col2 = st.columns(2)
    with col1:
        selected_month = st.selectbox("月份", ["全部"] + months)
    with col2:
        selected_category = st.selectbox("分类", ["全部"] + CATEGORIES)

    # --- 数据表格 ---
    month_param = None if selected_month == "全部" else selected_month
    cat_param = None if selected_category == "全部" else selected_category
    records = get_records(month=month_param, category=cat_param)

    if not records:
        st.info("暂无账目记录")
    else:
        df = pd.DataFrame(records)
        df.rename(columns={
            "id": "ID", "amount": "金额", "category": "分类",
            "date": "日期", "note": "备注"
        }, inplace=True)
        st.dataframe(df, use_container_width=True, hide_index=True)

    # --- 删除区 ---
    st.subheader("删除账目")
    with st.form("delete_form", clear_on_submit=True):
        record_id = st.number_input("输入要删除的账目 ID", min_value=1, step=1)
        submitted = st.form_submit_button("删除")

        if submitted:
            ok = delete_record(record_id)
            if ok:
                st.success(f"已删除 ID={record_id} 的账目")
                st.rerun()
            else:
                st.error(f"未找到 ID={record_id} 的账目")
