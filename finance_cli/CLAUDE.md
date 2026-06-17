# 记账工具 (Finance Tracker)

Python Web 记账工具，基于 Streamlit + SQLite3，支持账目增删查和分类统计。

## 项目结构

```
finance_cli/
├── app.py                # 入口：页面标题 + 侧边栏导航 + 路由分发
├── config.py             # 常量定义（6 个预设分类等）
├── database.py           # 数据库初始化 + 全部 CRUD 操作
├── views/
│   ├── __init__.py
│   ├── add_record.py     # "添加账目"页面的 UI 渲染
│   ├── view_list.py      # "查看列表"页面的 UI 渲染
│   └── statistics.py     # "分类统计"页面的 UI 渲染
├── CLAUDE.md
└── requirements.txt
```

## 技术栈

- **Python 3.x** + **Streamlit** (Web 界面)
- **SQLite3** (数据存储，Python 内置)
- **pandas** (数据处理，随 Streamlit 安装)

## 数据库

单表 `finance.db`：

| 字段     | 类型    | 说明                   |
| -------- | ------- | ---------------------- |
| id       | INTEGER | 主键，自增             |
| amount   | REAL    | 金额，非空             |
| category | TEXT    | 分类，6 选 1           |
| date     | TEXT    | 日期，YYYY-MM-DD       |
| note     | TEXT    | 备注，默认空           |

## 启动方式

```bash
pip install streamlit
streamlit run app.py
```

## 代码规范

- 所有 UI 逻辑放在 `views/*.py`，通过 `render()` 函数暴露
- 所有数据库操作放在 `database.py`
- 硬编码常量（分类列表等）放在 `config.py`
- `app.py` 只做导航路由，不写业务逻辑
