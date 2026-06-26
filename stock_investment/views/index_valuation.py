"""指数估值 - PE/PB 当前值及历史分位点"""

import streamlit as st
import fetcher

EVA_COLORS = {
    "low": {"bg": "#dcfce7", "text": "#16a34a", "label": "🟢 低估"},
    "normal": {"bg": "#fef9c3", "text": "#ca8a04", "label": "🟡 正常"},
    "high": {"bg": "#fee2e2", "text": "#ef4444", "label": "🔴 高估"},
}


def _render_card(item: dict):
    """渲染单个指数估值卡片"""
    eva = item["eva_type"]
    color = EVA_COLORS.get(eva, EVA_COLORS["normal"])

    with st.container(border=True):
        # 标题行
        st.markdown(f"**{item['name']}**  `{item['code']}`")

        # PE 行
        col1, col2 = st.columns([1, 1])
        with col1:
            st.metric("PE", f"{item['pe']:.2f}" if item['pe'] else "--")
            st.progress(
                min(item["pe_percentile"] / 100, 1.0),
                text=f"分位 {item['pe_percentile']:.0f}%",
            )
        with col2:
            st.metric("PB", f"{item['pb']:.2f}" if item['pb'] else "--")
            st.progress(
                min(item["pb_percentile"] / 100, 1.0),
                text=f"分位 {item['pb_percentile']:.0f}%",
            )

        # 估值评级标签
        st.markdown(
            f"<span style='color:{color['text']};font-weight:bold;font-size:1.1em;'>{color['label']}</span>",
            unsafe_allow_html=True,
        )


def render():
    st.subheader("📊 指数估值")

    data = fetcher.fetch_index_valuation()
    if not data:
        st.warning("暂无法获取指数估值数据，请稍后重试")
        return

    # 数据日期
    date_str = data[0].get("date", "")
    st.caption(f"数据日期：{date_str}  |  分位点越低，估值越低，投资性价比越高")

    st.write("---")

    # 估值卡网格：2列
    cols = st.columns(2)
    for i, item in enumerate(data):
        with cols[i % 2]:
            _render_card(item)

    # 底部说明
    st.divider()
    st.caption(
        "数据来源：蛋卷基金。"
        "PE/PB 分位点为历史百分位，0% 表示处于历史最低估值区间，100% 表示处于历史最高估值区间。"
        "仅用于个人参考，不构成投资建议。"
    )
