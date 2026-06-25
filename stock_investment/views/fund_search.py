"""基金搜索与添加"""

import streamlit as st
import database as db
import fetcher


def _on_add():
    """Callback: add fund to watchlist and prepare navigation"""
    info = st.session_state.get("search_result")
    if not info or db.is_in_watchlist(info["code"]):
        return
    db.add_to_watchlist(info["code"], info["name"], info.get("fund_type", ""))
    nav_list = fetcher.fetch_fund_nav_history(info["code"], page_size=60)
    if nav_list:
        db.save_nav_batch(info["code"], nav_list)
    st.session_state["search_result"] = None
    st.session_state["pending_nav"] = True
    # Reset selectbox to default so it doesn't re-trigger on next visit
    st.session_state["add_action"] = "-- 选择操作 --"


def render():
    st.subheader("🔍 搜索基金")

    if "search_result" not in st.session_state:
        st.session_state["search_result"] = None
    if "pending_nav" not in st.session_state:
        st.session_state["pending_nav"] = False

    # Search form
    with st.form("search_form"):
        col1, col2 = st.columns([3, 1])
        with col1:
            code = st.text_input(
                "输入基金代码（6位数字）",
                max_chars=6,
                placeholder="例如：000001",
                key="search_code",
            )
        with col2:
            submitted = st.form_submit_button("搜索", use_container_width=True)

        if submitted and code:
            if len(code) != 6 or not code.isdigit():
                st.warning("请输入正确的6位数字基金代码")
                st.session_state["search_result"] = None
            elif db.is_in_watchlist(code):
                st.info(f"基金 {code} 已在自选列表中")
                st.session_state["search_result"] = None
            else:
                info = fetcher.fetch_fund_info(code)
                if not info:
                    st.error(f"未找到基金 {code}，请检查代码是否正确")
                    st.session_state["search_result"] = None
                else:
                    st.session_state["search_result"] = info

    # Display search result
    info = st.session_state.get("search_result")
    if not info:
        return

    st.success(f"找到基金：**{info['name']}**")
    st.write(f"基金代码：{info['code']}")

    if db.is_in_watchlist(info["code"]):
        st.info(f"基金 {info['code']} 已在自选列表中")
        st.session_state["search_result"] = None
        st.rerun()
        return

    # Add to watchlist via selectbox (avoids button widget ID issues)
    st.selectbox(
        "操作",
        options=["-- 选择操作 --", "加入自选"],
        key="add_action",
        on_change=_on_add,
        label_visibility="collapsed",
    )
