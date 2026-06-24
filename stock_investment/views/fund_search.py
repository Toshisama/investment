"""基金搜索与添加"""

import streamlit as st
import database as db
import fetcher


def render():
    st.subheader("🔍 搜索基金")

    # 初始化 session state
    if "search_result" not in st.session_state:
        st.session_state["search_result"] = None

    col1, col2 = st.columns([3, 1])
    with col1:
        code = st.text_input(
            "输入基金代码（6位数字）",
            max_chars=6,
            placeholder="例如：000001",
            key="search_code",
        )
    with col2:
        search_clicked = st.button("搜索", use_container_width=True)

    # 搜索逻辑
    if search_clicked and code:
        if len(code) != 6 or not code.isdigit():
            st.warning("请输入正确的6位数字基金代码")
            st.session_state["search_result"] = None
            return

        if db.is_in_watchlist(code):
            st.info(f"基金 {code} 已在自选列表中")
            st.session_state["search_result"] = None
            return

        with st.spinner("正在查询基金信息..."):
            info = fetcher.fetch_fund_info(code)

        if not info:
            st.error(f"未找到基金 {code}，请检查代码是否正确")
            st.session_state["search_result"] = None
            return

        st.session_state["search_result"] = info
        st.rerun()

    # 显示缓存搜索结果和添加按钮
    info = st.session_state.get("search_result")
    if not info:
        return

    # 显示基金信息
    st.success(f"找到基金：**{info['name']}**")
    st.write(f"基金代码：{info['code']}")

    if db.is_in_watchlist(info["code"]):
        st.info(f"基金 {info['code']} 已在自选列表中")
        st.session_state["search_result"] = None
        return

    if st.button("➕ 加入自选", type="primary"):
        ok = db.add_to_watchlist(info["code"], info["name"],
                                 info.get("fund_type", ""))
        if ok:
            # 同时拉取历史净值
            with st.spinner("正在获取历史净值数据..."):
                nav_list = fetcher.fetch_fund_nav_history(
                    info["code"], page_size=60)
                if nav_list:
                    db.save_nav_batch(info["code"], nav_list)
                    st.success(
                        f"已加入自选，并获取 {len(nav_list)} 条净值数据")
                else:
                    st.success("已加入自选（暂无历史净值数据）")
            st.session_state["search_result"] = None
            st.rerun()
        else:
            st.error("添加失败，请重试")
