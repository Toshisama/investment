"""基金数据追踪工具 - 主入口"""

import streamlit as st
import database as db
from views import fund_search, watchlist, fund_detail, holding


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

    # 侧边栏导航
    with st.sidebar:
        st.subheader("导航")

        # 如果正在查看详情或持仓，跳回对应页面
        if "detail_code" in st.session_state:
            page = st.radio(
                "页面",
                ["自选看板", "搜索添加", "走势详情", "持仓管理"],
                index=2,
                label_visibility="collapsed",
            )
        elif "holding_code" in st.session_state:
            page = st.radio(
                "页面",
                ["自选看板", "搜索添加", "走势详情", "持仓管理"],
                index=3,
                label_visibility="collapsed",
            )
        else:
            page = st.radio(
                "页面",
                ["自选看板", "搜索添加"],
                index=0,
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
    else:
        watchlist.render()


if __name__ == "__main__":
    main()
