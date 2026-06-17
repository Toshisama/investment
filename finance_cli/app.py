"""记账工具 - 入口文件"""

import streamlit as st
from database import init_db
from views import add_record, view_list, statistics

# 页面配置
st.set_page_config(page_title="记账工具", page_icon="💰", layout="wide")

# 初始化数据库
init_db()

# 侧边栏导航
st.sidebar.title("💰 记账工具")
page = st.sidebar.radio("导航", ["添加账目", "查看列表", "分类统计"])

# 路由分发
if page == "添加账目":
    add_record.render()
elif page == "查看列表":
    view_list.render()
elif page == "分类统计":
    statistics.render()
