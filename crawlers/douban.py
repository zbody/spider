"""
豆瓣图书爬虫

爬取目标：豆瓣图书搜索结果
解析策略：豆瓣搜索页是 SPA，数据嵌入在 window.__DATA__ JSON 中，
          直接提取并解析 JSON 获取搜索结果。
"""
import json
import logging
import re
from typing import Optional

import config
import requests

logger = logging.getLogger(__name__)


def search(keyword: str, max_results: int = 30) -> list[dict]:
    """
    搜索豆瓣图书

    Args:
        keyword: 搜索关键词
        max_results: 最多返回图书数量

    Returns:
        图书列表，每项为字典
    """
    url = config.DOUBAN["search_url"]
    params = config.DOUBAN["params"].copy()
    params["search_text"] = keyword

    session = requests.Session()
    session.headers.update(config.HEADERS)
    session.headers["Referer"] = "https://www.douban.com/"

    try:
        resp = session.get(url, params=params, timeout=config.REQUEST_TIMEOUT)
        resp.encoding = "utf-8"
    except requests.RequestException as e:
        logger.error("豆瓣请求失败: %s", e)
        return []

    books = _parse_json_data(resp.text, max_results)
    logger.info("豆瓣搜索 '%s': 解析到 %d 条图书", keyword, len(books))
    return books


def _parse_json_data(html: str, max_results: int) -> list[dict]:
    """
    从豆瓣搜索页的 window.__DATA__ JSON 中提取图书数据
    """
    match = re.search(r'window\.__DATA__\s*=\s*(\{.+?\})\s*;', html, re.DOTALL)
    if not match:
        logger.warning("未能找到豆瓣 __DATA__ 数据")
        return []

    try:
        data = json.loads(match.group(1))
    except json.JSONDecodeError as e:
        logger.error("豆瓣 JSON 解析失败: %s", e)
        return []

    items = data.get("items", [])
    books = []

    for item in items[:max_results]:
        # 只处理 search_subject 类型的真实图书
        if item.get("tpl_name") != "search_subject":
            continue
        book = _extract_book(item)
        if book and book["title"]:
            books.append(book)

    return books


def _extract_book(item: dict) -> Optional[dict]:
    """
    从豆瓣搜索结果 JSON 项（search_subject 类型）中提取图书信息

    关键字段：
    - title: 书名
    - abstract: "作者 / 译者 / 出版社 / 日期 / 价格"
    - abstract_2: 同 abstract（部分条目只有这个）
    - cover_url: 封面图
    - rating: {"value": 9.2, "star_count": 4.5, "count": 709}
    - url: 图书详情页 URL
    - topics: 标签列表
    """
    title = item.get("title", "").strip()
    if not title:
        return None

    # 解析 abstract — 格式: "[国家] 作者 / 译者 / 出版社 / 日期 / 价格"
    abstract = item.get("abstract", "") or item.get("abstract_2", "")
    author, publisher, price = _parse_abstract(abstract)

    # 评分
    rating_data = item.get("rating")
    rating = None
    rating_count = None
    if rating_data and isinstance(rating_data, dict):
        rating = rating_data.get("value")
        rating_count = rating_data.get("count")

    # 封面图
    image_url = item.get("cover_url", "")

    # 详情页 URL
    detail_url = item.get("url", "")
    if detail_url and not detail_url.startswith("http"):
        detail_url = "https:" + detail_url

    return {
        "source": "douban",
        "title": title,
        "author": author,
        "publisher": publisher,
        "price": price,
        "original_price": None,
        "rating": rating,
        "rating_count": rating_count,
        "image_url": image_url,
        "detail_url": detail_url,
    }


def _parse_abstract(text: str) -> tuple[str, str, Optional[float]]:
    """
    解析豆瓣 abstract 字段

    格式: "[美] 埃里克 • 马瑟斯（Eric Matthes） / 袁国忠 / 人民邮电出版社 / 2023-5 / 109.80元"
    返回: (作者, 出版社, 价格)
    """
    import re
    author = ""
    publisher = ""
    price = None

    if not text:
        return author, publisher, price

    # 按 / 分割
    parts = [p.strip() for p in text.split("/")]

    if len(parts) >= 5:
        # [国家] 作者（译著） / 译者 / 出版社 / 日期 / 价格
        author_part = parts[0]
        # 去掉国家前缀如 [美]
        author_match = re.match(r"\[.*?\]\s*(.*)", author_part)
        author = author_match.group(1) if author_match else author_part
        publisher = parts[2] if len(parts) > 2 else ""
        # 价格是最后一个部分，去掉"元"
        price_text = parts[-1].replace("元", "").strip()
        price = _safe_float(price_text)
    elif len(parts) == 2:
        # 只有两部分，可能是 "作者 / 出版社" 或其他
        author = parts[0]
        publisher = parts[1]
    elif len(parts) >= 2:
        author = parts[0]
        publisher = parts[1] if len(parts) > 1 else ""

    return author, publisher, price


def _safe_float(text: str) -> Optional[float]:
    """安全转浮点数"""
    try:
        return float(text)
    except (ValueError, TypeError):
        return None


if __name__ == "__main__":
    # 独立测试
    logging.basicConfig(level=logging.INFO)
    results = search("Python")
    for b in results[:5]:
        print(f"  {b['title']:<40s}  {b['author']:<15s}  ⭐{b['rating']}  ¥{b['price']}")
