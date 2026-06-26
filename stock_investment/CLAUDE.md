# 基金数据追踪工具 (Fund Tracker)

Python Web 基金数据追踪工具，基于 Streamlit + SQLite3 + Plotly，支持自选基金管理、净值走势图、持仓收益计算、持仓分析（行业分布/重叠/集中度）、风险指标、指数估值、QDII 溢价监控、持仓变动邮件通知。

## 项目结构

```
stock_investment/
├── app.py                # 入口：页面标题 + 侧边栏导航 + 路由分发
├── config.py             # 常量定义（API 端点、数据库名、图表周期、SMTP 配置）
├── database.py           # 数据库初始化 + 全部 CRUD 操作
├── fetcher.py            # 数据抓取（天天基金实时估值 + 东方财富历史净值/持仓/行业分类）
├── check_holdings.py     # CLI 脚本：检测基金持仓变动并邮件通知（配合 cron 使用）
├── views/
│   ├── __init__.py
│   ├── fund_search.py         # "搜索添加"页面：输入代码查基金 → 加入自选
│   ├── watchlist.py           # "自选看板"页面：列表展示净值/涨跌/盈亏/持仓股票
│   ├── fund_detail.py         # "走势详情"页面：净值折线图 + 涨跌柱状图
│   ├── holding.py             # "持仓管理"页面：持仓录入/编辑/删除
│   ├── holdings_analysis.py   # "持仓分析"页面：行业分布/重叠/集中度分析
│   └── index_valuation.py     # "指数估值"页面：主要指数PE/PB及历史分位点
│   └── qdii_premium.py        # "QDII溢价"页面：跨境基金实时估值偏离监控
├── CLAUDE.md
└── requirements.txt
```

## 技术栈

- **Python 3.x** + **Streamlit** (Web 界面)
- **SQLite3** (数据存储，Python 内置)
- **plotly** (交互式图表)
- **pandas** (数据处理)
- **requests** (HTTP 请求)

## 数据库

SQLite 单文件 `fund_tracker.db`，5 张表：

### watchlist（自选基金）

| 字段      | 类型    | 说明                 |
| --------- | ------- | -------------------- |
| id        | INTEGER | 主键，自增           |
| code      | TEXT    | 基金代码，唯一，非空 |
| name      | TEXT    | 基金名称，非空       |
| fund_type | TEXT    | 基金类型             |
| added_at  | TEXT    | 添加时间，自动生成   |

### nav_history（净值历史）

| 字段         | 类型    | 说明                        |
| ------------ | ------- | --------------------------- |
| id           | INTEGER | 主键，自增                  |
| code         | TEXT    | 基金代码，非空              |
| date         | TEXT    | 净值日期，YYYY-MM-DD        |
| nav          | REAL    | 单位净值，非空              |
| acc_nav      | REAL    | 累计净值                    |
| daily_return | REAL    | 日涨跌幅（%），默认 0       |
| UNIQUE       |         | (code, date) 联合唯一       |

### holdings（持仓记录）

| 字段       | 类型    | 说明                 |
| ---------- | ------- | -------------------- |
| id         | INTEGER | 主键，自增           |
| code       | TEXT    | 基金代码，外键       |
| amount     | REAL    | 买入金额（元）       |
| shares     | REAL    | 持有份额             |
| buy_date   | TEXT    | 买入日期，YYYY-MM-DD |
| buy_nav    | REAL    | 买入时净值           |
| note       | TEXT    | 备注                 |
| created_at | TEXT    | 创建时间，自动生成   |

### fund_holdings（基金持仓股票，季度报告）

| 字段         | 类型    | 说明                              |
| ------------ | ------- | --------------------------------- |
| id           | INTEGER | 主键，自增                        |
| code         | TEXT    | 基金代码，外键                    |
| report_date  | TEXT    | 报告期，YYYY-MM-DD（季度末）      |
| stock_code   | TEXT    | 股票代码                          |
| stock_name   | TEXT    | 股票名称                          |
| ratio        | REAL    | 占净值比例（%）                   |
| shares       | REAL    | 持股数（万股）                    |
| market_value | REAL    | 持仓市值（万元）                  |
| UNIQUE       |         | (code, report_date, stock_code) 联合唯一 |

### stock_industry（股票行业分类缓存）

| 字段       | 类型    | 说明                              |
| ---------- | ------- | --------------------------------- |
| stock_code | TEXT    | 股票代码，主键                    |
| stock_name | TEXT    | 股票名称，非空                    |
| industry   | TEXT    | 行业分类（东方财富 F10 sshy / push2 f127） |
| sector     | TEXT    | 板块/地区（F10 zqlb / push2 f128） |
| updated_at | TEXT    | 更新时间，自动生成                |

- 行业数据首次访问"持仓分析"页面时自动批量拉取并缓存
- 失败结果也缓存为"未知"，避免重复请求
- 可通过页面"重试获取"按钮手动刷新"未知"股票

## 启动方式

```bash
cd d:/AICoding/stock_investment
pip install -r requirements.txt
streamlit run app.py
```

## 数据来源

使用公开接口免费抓取，无需 API Key：

| 接口               | 来源       | 用途             |
| ------------------ | ---------- | ---------------- |
| fundgz.1234567.com.cn | 天天基金   | 实时估值、名称   |
| api.fund.eastmoney.com | 东方财富   | 历史净值         |
| fundf10.eastmoney.com | 东方财富   | 基金持仓（前10大重仓股，季度报告） |
| emweb.securities.eastmoney.com | 东方财富   | A股公司概况（F10，含行业分类 sshy） |
| push2.eastmoney.com | 东方财富   | 股票行业分类（f127，港股/美股兜底） |
| searchadapter.eastmoney.com | 东方财富   | 股票搜索（非A股获取精确 market code） |
| danjuanfunds.com | 蛋卷基金   | 指数估值（PE/PB/分位点/估值评级） |

请求头必须带 `Referer: https://fund.eastmoney.com/`，否则会被拒。

`fetch_fund_holdings()` 返回的是 JSONP 格式（`var apidata={...}`），需先提取 `content` 字段中的 HTML 再用正则解析表格。

## 股票行业分类

`fetcher.fetch_stock_industry(code)` 采用双层策略：

| 股票类型 | 主数据源 | 降级方案 |
| -------- | -------- | -------- |
| A 股（6位数字） | F10 API (`sshy`) | push2 API (`f127`) |
| 港股（5位数字） | 搜索 API 定位 + push2 | 标记"未知" |
| 美股（字母代码） | 搜索 API 定位 + push2 | 标记"未知" |

- A 股代码格式：上海 `SH600519`，深圳 `SZ002371`
- F10 API 限流比 push2 宽松，A 股 48 只连续请求零失败
- push2 API 约 20 次连续请求后触发限流（`RemoteDisconnected` / `502`）
- 行业数据持久化缓存到 `stock_industry` 表，后续访问秒开

## 代码规范

- 所有 UI 逻辑放在 `views/*.py`，通过 `render()` 函数暴露
- 所有数据库操作放在 `database.py`
- 外部数据抓取放在 `fetcher.py`
- 硬编码常量（API 端点、图表周期等）放在 `config.py`
- `app.py` 只做导航路由，不写业务逻辑

## Session State 使用

项目中用 `st.session_state` 管理以下跨渲染状态：

| Key            | 用途                   | 设置位置         |
| -------------- | ---------------------- | ---------------- |
| `search_result` | 缓存搜索结果           | fund_search.py   |
| `detail_code`  | 当前查看走势图的基金代码 | watchlist.py     |
| `holding_code`  | 当前编辑持仓的基金代码   | watchlist.py     |
| `pending_page`  | 跨页面导航目标           | 各视图触发       |

- `detail_code` 和 `holding_code` 互斥，不同时存在
- `search_result` 在加入自选或新搜索后清除
- `pending_page` 用于在视图间跳转（如持仓分析页→自选看板），`app.py` 消费后自动清除
- "持仓分析""指数估值""QDII溢价"页面始终在导航栏可见，不依赖 session state 条件

## 基金持仓股票

自选看板中每只基金通过 `st.expander("📋 持仓股票 (2026Q2)")` 折叠展示最新季度持仓：

- 数据由 `db.get_latest_holdings(code)` 获取（按 report_date DESC 取最新一期前 10 条）
- 占净值比例 ≥5% 的股票用红色高亮（`#ef4444`），其余灰色（`#6b7280`）
- 首次加载时如无数据，展示「暂无数据」提示
- 数据由 `check_holdings.py` 或手动调用 `fetcher.fetch_fund_holdings()` 写入

## 持仓分析页面

`views/holdings_analysis.py` 提供跨基金持仓综合分析，含 4 个模块：

1. **行业分布** — 饼图 + 明细表格，按东方财富行业分类汇总所有自选基金的持仓权重
2. **重仓股重叠** — 展示被多只基金共同持有的股票，可展开查看具体基金列表
3. **基金行业配置** — 下拉选择单只基金，饼图展示其行业分配
4. **集中度分析** — 横向柱状图 + 表格，展示每只基金前 3/5/10 大重仓占比

**数据加载机制**：
- 首次访问时自动调用 `fetcher.fetch_stock_industry()` 批量获取行业数据
- 连续 5 次 API 失败后提前终止，剩余股票标记"未知"跳过后台重试
- 有"未知"股票时显示「🔄 重试获取」按钮，手动触发（间隔 0.6s）
- 所有结果（成功和失败）均缓存到 `stock_industry` 表

## 风险指标

`views/fund_detail.py` 走势详情页在基础统计下方展示专业风险指标：

| 指标 | 计算方式 | 数据来源 |
|------|---------|---------|
| 年化收益率 | `(1+总收益率)^(1/年数)-1` | `nav` |
| 年化波动率 | `日收益率标准差 × √252` | `daily_return` |
| 最大回撤 | `min((nav - cummax)/cummax)` | `nav` |
| 夏普比率 | `(年化收益 - 无风险利率) / 年化波动率` | 综合 |

- 指标随选择的时间段（近1月/3月/6月/1年）联动变化
- 时间段<90天时显示"年化指标仅供参考"警告
- 数据不足5条时不显示

## 指数估值

`views/index_valuation.py` 展示 12 个主要指数的 PE/PB 当前值及历史分位点：

**数据来源**：蛋卷基金公开 API (`danjuanfunds.com/djapi/index_eva/dj`)，无需 Key

**覆盖指数**：
| 分类 | 指数 |
|------|------|
| A 股 | 沪深300、上证50、科创50、创业板指、中证500 |
| 行业 | 红利低波、证券公司、中概互联50 |
| 海外 | 标普500、纳指100、恒生指数、恒生科技 |

- 2 列卡片网格，每卡显示 PE/PB 数值 + 分位进度条 + 估值评级
- 估值颜色：🟢低估 / 🟡正常 / 🔴高估
- 分位点 0%=历史最低，100%=历史最高

## QDII 溢价监控

`views/qdii_premium.py` 监控跨境基金的实时估值与最新净值偏离：

**跨境基金识别**（`db.get_overseas_fund_codes(min_ratio=0.5)`）：
- 名称含 "QDII" 的基金
- 最新持仓中海外股票（非6位纯数字）占比 ≥50% 的基金

**显示内容**：
- 概览行：跨境基金数 / 平均偏离 / 最大偏离
- 每只基金卡片：最新净值、实时估值、估值偏离率、今日涨跌、净值日期
- 颜色标记：📈高溢价（红>2%）/ 📉折价（绿<-2%）/ ➖正常

复用已有 `fetch_fund_realtime()` 的 `valuation` 字段，零新 API。

## 持仓变动检测（check_holdings.py）

独立 CLI 脚本，不依赖 Streamlit，配合 cron / 任务计划程序每天运行一次。

**流程**：
1. 遍历所有自选基金
2. 调用 `fetcher.fetch_fund_holdings(code)` 获取最新持仓
3. 对比 DB 中已存储的报告期：同报告期 → 跳过；新报告期 → 比较持仓差异
4. 差异类型：新增股票、移除股票、占净值比例变化 >2%
5. 有变动时发邮件通知，无变动时仅记录日志
6. 始终保存最新数据到 DB

**定时任务示例**：
```bash
# Linux/Mac crontab（早9点）
0 9 * * * cd /d/AICoding/stock_investment && python check_holdings.py

# Windows 任务计划程序
# 程序: python, 参数: check_holdings.py, 起始于: d:\AICoding\stock_investment
```

## 邮件通知配置

在 [config.py](config.py) 中配置 SMTP 信息（通过环境变量或直接填写）：

```python
SMTP_HOST = "smtp.163.com"      # 或 smtp.qq.com
SMTP_PORT = 465                  # 465=SSL, 587=STARTTLS
SMTP_USER = "xxx@163.com"        # 发件邮箱
SMTP_PASS = "授权码"              # 非邮箱密码，在邮箱设置中开启 SMTP 后获取
NOTIFY_EMAIL = "xxx@163.com"    # 接收通知的邮箱
```

- 使用 Python 内置 `smtplib.SMTP_SSL`，零额外依赖
- 163 邮箱开启 SMTP：设置 → POP3/SMTP/IMAP → 开启 SMTP 服务 → 获取授权码
- QQ 邮箱开启 SMTP：设置 → 账户 → POP3/SMTP 服务 → 开启 → 获取授权码

## 测试注意事项

- **测试完必须关闭 Streamlit**，避免端口残留导致后续测试用上旧代码：
  ```bash
  cmd //c "taskkill /F /IM streamlit.exe"
  ```
- 修改代码后如有 `__pycache__` 残留，可能导致 Streamlit 加载旧字节码。清理方法：
  ```bash
  find . -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null
  ```
- 验证 Streamlit 是否真正重启：换一个新端口（`--server.port 8502`）测试

<!-- superpowers-zh:begin (do not edit between these markers) -->
# Superpowers-ZH 中文增强版

本项目已安装 superpowers-zh 技能框架（20 个 skills）。

## 核心规则

1. **收到任务时，先检查是否有匹配的 skill** — 哪怕只有 1% 的可能性也要检查
2. **设计先于编码** — 收到功能需求时，先用 brainstorming skill 做需求分析
3. **测试先于实现** — 写代码前先写测试（TDD）
4. **验证先于完成** — 声称完成前必须运行验证命令

## 可用 Skills

Skills 位于 `.claude/skills/` 目录，每个 skill 有独立的 `SKILL.md` 文件。

- **brainstorming**: 在任何创造性工作之前必须使用此技能——创建功能、构建组件、添加功能或修改行为。在实现之前先探索用户意图、需求和设计。
- **chinese-code-review**: 中文 review 沟通参考——话术模板、分级标注（必须修复/建议修改/仅供参考）、国内团队常见反模式应对。仅在用户显式 /chinese-code-review 时调用，不要根据上下文自动触发。
- **chinese-commit-conventions**: 中文 commit 与 changelog 配置参考——Conventional Commits 中文适配、commitlint/husky/commitizen 中文模板、conventional-changelog 中文配置。仅在用户显式 /chinese-commit-conventions 时调用，不要根据上下文自动触发。
- **chinese-documentation**: 中文文档排版参考——中英文空格、全半角标点、术语保留、链接格式、中文文案排版指北约定。仅在用户显式 /chinese-documentation 时调用，不要根据上下文自动触发。
- **chinese-git-workflow**: 国内 Git 平台配置参考——Gitee、Coding.net、极狐 GitLab、CNB 的 SSH/HTTPS/凭据/CI 接入差异与镜像同步配置。仅在用户显式 /chinese-git-workflow 时调用，不要根据上下文自动触发。
- **dispatching-parallel-agents**: 当面对 2 个以上可以独立进行、无共享状态或顺序依赖的任务时使用
- **executing-plans**: 当你有一份书面实现计划需要在单独的会话中执行，并设有审查检查点时使用
- **finishing-a-development-branch**: 当实现完成、所有测试通过、需要决定如何集成工作时使用——通过提供合并、PR 或清理等结构化选项来引导开发工作的收尾
- **mcp-builder**: MCP 服务器构建方法论 — 系统化构建生产级 MCP 工具，让 AI 助手连接外部能力
- **receiving-code-review**: 收到代码审查反馈后、实施建议之前使用，尤其当反馈不明确或技术上有疑问时——需要技术严谨性和验证，而非敷衍附和或盲目执行
- **requesting-code-review**: 完成任务、实现重要功能或合并前使用，用于验证工作成果是否符合要求
- **subagent-driven-development**: 当在当前会话中执行包含独立任务的实现计划时使用
- **systematic-debugging**: 遇到任何 bug、测试失败或异常行为时使用，在提出修复方案之前执行
- **test-driven-development**: 在实现任何功能或修复 bug 时使用，在编写实现代码之前
- **using-git-worktrees**: 当需要开始与当前工作区隔离的功能开发，或在执行实现计划之前使用——通过原生工具或 git worktree 回退机制确保隔离工作区存在
- **using-superpowers**: 在开始任何对话时使用——确立如何查找和使用技能，要求在任何响应（包括澄清性问题）之前调用 Skill 工具
- **verification-before-completion**: 在宣称工作完成、已修复或测试通过之前使用，在提交或创建 PR 之前——必须运行验证命令并确认输出后才能声称成功；始终用证据支撑断言
- **workflow-runner**: 在 Claude Code / OpenClaw / Cursor 中直接运行 agency-orchestrator YAML 工作流——无需 API key，使用当前会话的 LLM 作为执行引擎。当用户提供 .yaml 工作流文件或要求多角色协作完成任务时触发。
- **writing-plans**: 当你有规格说明或需求用于多步骤任务时使用，在动手写代码之前
- **writing-skills**: 当创建新技能、编辑现有技能或在部署前验证技能是否有效时使用

## 如何使用

当任务匹配某个 skill 时，使用 `Skill` 工具加载对应 skill 并严格遵循其流程。绝不要用 Read 工具读取 SKILL.md 文件。

如果你认为哪怕只有 1% 的可能性某个 skill 适用于你正在做的事情，你必须调用该 skill 检查。
<!-- superpowers-zh:end -->
