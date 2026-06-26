"""基金数据追踪工具 - 主入口"""

import streamlit as st
import database as db
from views import fund_search, watchlist, fund_detail, holding, holdings_analysis, index_valuation, qdii_premium


@st.cache_resource
def _init_db_cached():
    """初始化数据库（仅首次运行，后续复用缓存）"""
    db.init_db()


def main():
    st.set_page_config(
        page_title="基金追踪",
        page_icon="📊",
        layout="wide",
    )
    st.title("📊 基金数据追踪")

    # 初始化数据库（仅首次运行）
    _init_db_cached()

    # 初始化导航状态
    if "current_page" not in st.session_state:
        st.session_state["current_page"] = "自选看板"

    # 处理来自其他页面的导航请求（必须在 radio widget 之前）
    if st.session_state.get("pending_nav"):
        st.session_state["pending_nav"] = False
        st.session_state["current_page"] = "自选看板"
    if st.session_state.get("pending_page"):
        st.session_state["current_page"] = st.session_state.pop("pending_page")

    # 确定可用页面
    has_detail = "detail_code" in st.session_state
    has_holding = "holding_code" in st.session_state

    if has_detail or has_holding:
        pages = ["自选看板", "搜索添加", "走势详情", "持仓管理", "持仓分析", "指数估值", "QDII溢价"]
        if has_detail:
            default_page = "走势详情"
        else:
            default_page = "持仓管理"
    else:
        pages = ["自选看板", "搜索添加", "持仓分析", "指数估值", "QDII溢价"]
        default_page = "自选看板"

    # 修正无效状态：当前页不在可用列表中时回退
    if st.session_state["current_page"] not in pages:
        st.session_state["current_page"] = default_page

    # 侧边栏导航
    with st.sidebar:
        st.subheader("导航")
        page = st.radio(
            "页面",
            pages,
            key="current_page",
            label_visibility="collapsed",
        )

        st.divider()
        st.caption("数据来源：天天基金 / 东方财富")
        st.caption("仅用于个人参考，不构成投资建议")

    # 路由
    if page == "搜索添加":
        fund_search.render()
    elif page == "走势详情":
        fund_detail.render()
    elif page == "持仓管理":
        holding.render()
    elif page == "持仓分析":
        holdings_analysis.render()
    elif page == "指数估值":
        index_valuation.render()
    elif page == "QDII溢价":
        qdii_premium.render()
    else:
        watchlist.render()


if __name__ == "__main__":
    main()
