"""添加账目页面"""

import streamlit as st
from config import CATEGORIES
from database import add_record


def render():
    st.header("添加账目")

    with st.form("add_form", clear_on_submit=True):
        amount = st.number_input("金额", min_value=0.01, step=0.01, format="%.2f")
        category = st.selectbox("分类", CATEGORIES)
        date = st.date_input("日期")
        note = st.text_input("备注", placeholder="选填")

        submitted = st.form_submit_button("提交")

        if submitted:
            add_record(amount, category, str(date), note)
            st.success(f"已添加：{amount} 元 [{category}] {date}")
