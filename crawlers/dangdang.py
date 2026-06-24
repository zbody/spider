"""
当当网爬虫

爬取目标：搜索结果页的商品列表
解析策略：通过 BeautifulSoup 解析 HTML 表格/列表
"""
import logging
import time
from typing import Optional

import config
import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)


def search(keyword: str, max_results: int = 30) -> list[dict]:
    """
    搜索当当网商品

    Args:
        keyword: 搜索关键词
        max_results: 最多返回商品数量

    Returns:
        商品列表，每项为字典
    """
    url = config.DANGDANG["search_url"]
    params = config.DANGDANG["params"].copy()
    params["key"] = keyword
    params["search_input"] = keyword

    session = requests.Session()
    session.headers.update(config.HEADERS)

    try:
        resp = session.get(url, params=params, timeout=config.REQUEST_TIMEOUT)
        resp.encoding = "gb2312"  # 当当使用 GB2312 编码
        soup = BeautifulSoup(resp.text, "lxml")
    except requests.RequestException as e:
        logger.error("当当请求失败: %s", e)
        return []

    products = _parse_results(soup, max_results)
    logger.info("当当搜索 '%s': 解析到 %d 条商品", keyword, len(products))
    return products


def _parse_results(soup: BeautifulSoup, max_results: int) -> list[dict]:
    """
    解析当当搜索结果页

    当当搜索结果在 <li class="line1"> / <li class="line2"> ... 中，
    每个 li 包含：
    - 书名: <p class="name"> 中的 <a> 标签
    - 现价: <span class="search_now_price">
    - 原价: <span class="search_pre_price">
    - 评论数: <a class="search_comment_num">
    - 图片: <a class="pic"> 下的 <img>
    """
    products = []
    # 使用 line1~lineN 选择所有搜索结果 li
    items = soup.select("li[class^='line']")

    for item in items[:max_results]:
        product = _extract_product(item)
        if product and product["title"]:
            products.append(product)

    return products


def _extract_product(li) -> Optional[dict]:
    """从单个 <li> 元素中提取商品信息"""
    # 标题 + 链接 — <p class="name"> 中的 <a>
    name_a = li.select_one("p.name a")
    if not name_a:
        return None

    title = name_a.get_text(strip=True)
    detail_url = name_a.get("href", "")
    if detail_url and not detail_url.startswith("http"):
        detail_url = "http:" + detail_url

    # 现价 — <span class="search_now_price">（直接在 span 里，不在 em 里）
    price_span = li.select_one("span.search_now_price")
    price = _parse_price(price_span.get_text(strip="") if price_span else "")

    # 原价 — <span class="search_pre_price">
    original_span = li.select_one("span.search_pre_price")
    original_price = _parse_price(original_span.get_text(strip="") if original_span else "")

    # 评论数 — <a class="search_comment_num">
    comment_a = li.select_one("a.search_comment_num")
    rating_count = None
    if comment_a:
        ct = comment_a.get_text(strip="")
        import re
        m = re.search(r"(\d+)", ct)
        if m:
            rating_count = int(m.group(1))

    # 图片 — <a class="pic"> 下的 <img>
    img_tag = li.select_one("a.pic img")
    image_url = img_tag.get("src", "") if img_tag else ""
    if image_url and not image_url.startswith("http"):
        image_url = "https:" + image_url

    return {
        "source": "dangdang",
        "title": title,
        "author": "",
        "publisher": "",
        "price": price,
        "original_price": original_price,
        "rating": None,
        "rating_count": rating_count,
        "image_url": image_url,
        "detail_url": detail_url,
    }


def _parse_price(text: str) -> Optional[float]:
    """从价格字符串中提取数字"""
    import re
    match = re.search(r"([\d.]+)", text)
    if match:
        return float(match.group(1))
    return None


if __name__ == "__main__":
    # 独立测试
    logging.basicConfig(level=logging.INFO)
    results = search("Python编程")
    for p in results[:5]:
        print(f"  {p['title']:<40s} ¥{p['price']}")
