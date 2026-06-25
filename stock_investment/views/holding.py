"""持仓录入与编辑"""

import streamlit as st
import database as db


def render():
    st.subheader("💰 持仓管理")

    code = st.session_state.get("holding_code")
    if not code:
        st.info("请从自选列表点「持仓」进入")
        return

    # 基金信息
    watchlist = db.get_watchlist()
    fund_info = next((f for f in watchlist if f["code"] == code), None)
    if fund_info:
        st.caption(f"**{fund_info['name']}**  `{code}`")
    else:
        st.caption(f"基金代码：`{code}`")

    # 现有持仓数据
    existing = db.get_holding(code)

    # 表单 key 使用基金代码，避免多基金间数据串扰
    with st.form(f"holding_form_{code}"):
        col1, col2 = st.columns(2)
        with col1:
            amount = st.number_input(
                "买入金额（元）",
                min_value=0.0,
                step=100.0,
                value=float(existing["amount"]) if existing else 0.0,
                help="总共投入了多少钱",
            )
            shares = st.number_input(
                "持有份额",
                min_value=0.0,
                step=100.0,
                value=float(existing["shares"]) if existing else 0.0,
                help="买了多少份（不知道可以填金额，系统帮你算）",
            )
        with col2:
            # date_input 默认今天，不需要额外判 None
            buy_date = st.date_input(
                "买入日期",
                value=existing["buy_date"] if existing else "today",
            )
            buy_nav = st.number_input(
                "买入时净值",
                min_value=0.0,
                step=0.01,
                format="%.4f",
                value=float(existing["buy_nav"]) if existing else 0.0,
                help="买入当天的单位净值",
            )
        note = st.text_input(
            "备注（可选）",
            value=existing["note"] if existing else "",
            placeholder="如：定投第一期",
        )

        col_save, col_delete, col_cancel = st.columns(3)
        with col_save:
            submitted = st.form_submit_button("💾 保存", type="primary")
        with col_delete:
            delete_btn = st.form_submit_button("🗑️ 删除持仓")
        with col_cancel:
            cancel_btn = st.form_submit_button("← 返回")

    if submitted:
        if amount <= 0 and shares <= 0:
            st.error("买入金额和份额至少填一项")
            return
        # 如果只填了金额没填份额，根据买入净值估算份额
        if shares <= 0 and buy_nav > 0 and amount > 0:
            shares = amount / buy_nav
        if buy_nav <= 0:
            st.error("请填写买入时净值")
            return

        db.upsert_holding(
            code,
            amount=amount,
            shares=shares,
            buy_date=str(buy_date),
            buy_nav=buy_nav,
            note=note,
        )
        st.success("持仓信息已保存")
        st.caption(f"份额：{shares:.2f} | 成本净值：{buy_nav:.4f}")

    if delete_btn:
        db.delete_holding(code)
        st.success("持仓记录已删除")
        st.rerun()

    if cancel_btn:
        del st.session_state["holding_code"]
        st.session_state["pending_nav"] = True
        st.rerun()
