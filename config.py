"""全局配置"""
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# --- 数据库 ---
DATABASE_PATH = os.path.join(BASE_DIR, "price_compare.db")

# --- 请求配置 ---
REQUEST_TIMEOUT = 10  # 秒
MAX_RETRIES = 3

# 通用请求头模板
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/125.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}

# --- 当当网 ---
DANGDANG = {
    "search_url": "http://search.dangdang.com/",
    "params": {
        "key": "",       # 搜索关键词（动态替换）
        "action": "search",
        "search_input": "",
    },
    "max_results": 30,
}

# --- 豆瓣 ---
DOUBAN = {
    "search_url": "https://search.douban.com/book/subject_search",
    "params": {
        "search_text": "",  # 搜索关键词（动态替换）
        "cat_": "1001",     # 1001 = 图书
    },
    "max_results": 30,
}
