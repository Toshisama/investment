"""持仓录入与编辑"""

import streamlit as st
import database as db
from datetime import date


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

    existing = db.get_holding(code)

    # 录入模式切换（表单外，即时响应）
    mode = st.radio(
        "录入模式",
        ["🚀 快速录入", "📋 明细录入"],
        horizontal=True,
        key=f"holding_mode_{code}",
        help="快速录入：填份额+市值+盈亏，系统自动算成本价 | 明细录入：逐项填写单笔买入信息",
    )

    if "快速录入" in mode:
        _render_fast_form(code, existing)
    else:
        _render_detail_form(code, existing)


def _render_fast_form(code: str, existing: dict | None):
    """快速录入：只填份额、市值、盈亏，自动推导成本和均价"""

    with st.form(f"holding_form_fast_{code}"):
        col1, col2 = st.columns(2)
        with col1:
            shares = st.number_input(
                "持有份额",
                min_value=0.0,
                step=100.0,
                value=float(existing["shares"]) if existing else 0.0,
                help="从券商/基金APP查看当前持有多少份",
            )
            current_value = st.number_input(
                "当前持有金额（元）",
                min_value=0.0,
                step=100.0,
                value=0.0,
                help="当前持仓市值，即APP上显示的「持有金额/最新市值」",
            )
        with col2:
            profit_loss = st.number_input(
                "累计盈亏（元）",
                step=100.0,
                value=0.0,
                help="APP上显示的「累计收益」，正数=盈利，负数=亏损",
            )
            st.caption("💡 盈利填正数，亏损填负数（如 -500）")

        note = st.text_input(
            "备注（可选）",
            value=existing["note"] if existing else "",
            placeholder="如：定投合集、工资定投",
        )

        # 计算预览
        if shares > 0 and current_value > 0:
            cost = current_value - profit_loss
            avg_nav = cost / shares
            return_pct = (profit_loss / cost * 100) if cost > 0 else 0
            st.info(
                f"📊 推算：持仓成本 **¥{cost:,.2f}** ｜ "
                f"加权均价 **{avg_nav:.4f}** ｜ "
                f"累计收益率 **{return_pct:+.2f}%**"
            )

        col_save, col_delete, col_cancel = st.columns(3)
        with col_save:
            submitted = st.form_submit_button("💾 保存", type="primary")
        with col_delete:
            delete_btn = st.form_submit_button("🗑️ 删除持仓")
        with col_cancel:
            cancel_btn = st.form_submit_button("← 返回")

    if submitted:
        if shares <= 0:
            st.error("请填写持有份额")
        elif current_value <= 0:
            st.error("请填写当前持有金额")
        else:
            cost = current_value - profit_loss
            if cost <= 0:
                st.error(
                    f"持仓成本计算结果为 ¥{cost:,.2f}，"
                    "请检查累计盈亏是否正确（亏损金额不能超过持有金额）"
                )
            else:
                buy_nav = cost / shares
                db.upsert_holding(
                    code,
                    amount=cost,
                    shares=shares,
                    buy_date=str(date.today()),
                    buy_nav=buy_nav,
                    note=note,
                )
                st.success(f"已保存！持仓成本 ¥{cost:,.2f} ｜ 加权均价 {buy_nav:.4f}")

    if delete_btn:
        db.delete_holding(code)
        st.success("持仓记录已删除")
        st.rerun()

    if cancel_btn:
        del st.session_state["holding_code"]
        st.session_state["pending_nav"] = True
        st.rerun()


def _render_detail_form(code: str, existing: dict | None):
    """明细录入：逐项填写单笔买入信息（原有模式）"""

    with st.form(f"holding_form_detail_{code}"):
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
