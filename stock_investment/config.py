"""基金数据追踪工具 - 配置文件"""

# 数据库配置
DB_NAME = "fund_tracker.db"

# 东方财富 API 端点
API = {
    # 实时估值 (JSONP格式)
    "real_time": "https://fundgz.1234567.com.cn/js/{code}.js",
    # 历史净值
    "nav_history": "https://api.fund.eastmoney.com/f10/lsjz",
    # 基金持仓（前10大重仓股）
    "fund_holdings": "http://fundf10.eastmoney.com/FundArchivesDatas.aspx",
    # 基金基本信息（通过历史净值接口返回）
    # 股票行业分类（东方财富 push2 API）
    "stock_industry": "https://push2.eastmoney.com/api/qt/stock/get",
    # 股票搜索（东方财富，用于非A股获取精确 market code）
    "stock_search": "https://searchadapter.eastmoney.com/api/suggest/get",
    # A股公司概况（F10，含行业分类 sshy，比 push2 限流宽松）
    "stock_f10": "https://emweb.securities.eastmoney.com/PC_HSF10/CompanySurvey/CompanySurveyAjax",
    # 指数估值（蛋卷基金公开 API）
    "index_valuation": "https://danjuanfunds.com/djapi/index_eva/dj",
}

# 请求头（东方财富需要 Referer）
HEADERS = {
    "Referer": "https://fund.eastmoney.com/",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
}

# 关注的指数估值（index_code → 显示名称）
WATCH_INDICES = {
    # A 股
    "SH000300": "沪深300",
    "SH000016": "上证50",
    "SH000688": "科创50",
    "SZ399006": "创业板指",
    "SH000905": "中证500",
    # 行业
    "CSIH30269": "红利低波",
    "SZ399975": "证券公司",
    "CSIH30533": "中概互联50",
    # 海外
    "SP500": "标普500",
    "NDX": "纳指100",
    "HKHSI": "恒生指数",
    "HKHSTECH": "恒生科技",
}

# 默认展示的历史净值天数
DEFAULT_HISTORY_DAYS = 30

# 净值走势图可选时间范围
CHART_PERIODS = {
    "近1月": 30,
    "近3月": 90,
    "近6月": 180,
    "近1年": 365,
}

# 邮件推送配置（通过环境变量或直接填写）
# QQ邮箱: 设置 → 账户 → 开启SMTP → 获取授权码
# 163邮箱: 设置 → POP3/SMTP/IMAP → 开启SMTP → 获取授权码
SMTP_HOST = "smtp.163.com"       # smtp.qq.com / smtp.163.com
SMTP_PORT = 465       # 587 (STARTTLS) 或 465 (SSL)
SMTP_USER = "toshi_j@163.com"        # 发件邮箱地址
SMTP_PASS = "JFb4E3AUzXGk7zKd"        # SMTP 授权码（非邮箱密码）
NOTIFY_EMAIL = "toshi_j@163.com"     # 接收通知的邮箱
