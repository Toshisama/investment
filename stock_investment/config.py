"""基金数据追踪工具 - 配置文件"""

# 数据库配置
DB_NAME = "fund_tracker.db"

# 东方财富 API 端点
API = {
    # 实时估值 (JSONP格式)
    "real_time": "https://fundgz.1234567.com.cn/js/{code}.js",
    # 历史净值
    "nav_history": "https://api.fund.eastmoney.com/f10/lsjz",
    # 基金基本信息（通过历史净值接口返回）
}

# 请求头（东方财富需要 Referer）
HEADERS = {
    "Referer": "https://fund.eastmoney.com/",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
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
