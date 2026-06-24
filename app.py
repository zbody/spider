"""
FastAPI 应用入口

提供：
- GET /          — 首页，搜索框
- POST /search   — 执行搜索（触发爬虫 + 入库 + 返回结果）
- GET /compare   — 查看某关键词的比价结果
- GET /stats     — 统计信息
"""
import logging
import asyncio
from concurrent.futures import ThreadPoolExecutor

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
templates = Jinja2Templates(directory="templates")

from contextlib import asynccontextmanager

import config
from db.repository import (
    init_db,
    batch_insert,
    get_comparison_result,
    get_crawl_stats,
    search_products,
)
from crawlers.dangdang import search as search_dangdang
from crawlers.douban import search as search_douban
from mmatch import match_products, normalize_title


@asynccontextmanager
async def lifespan(app):
    """应用生命周期管理"""
    init_db()
    logger.info("数据库初始化完成")
    yield


app = FastAPI(title="电商比价爬虫", version="1.0.0", lifespan=lifespan)


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 线程池 — 爬虫是阻塞 IO，放线程池里跑不阻塞事件循环
executor = ThreadPoolExecutor(max_workers=4)


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """首页 — 搜索框"""
    stats = get_crawl_stats()
    recent_dd = search_products("", source="dangdang", limit=5)
    recent_db = search_products("", source="douban", limit=5)
    return templates.TemplateResponse(request, "index.html", {
        "stats": stats,
        "recent_dangdang": recent_dd,
        "recent_douban": recent_db,
    })


@app.post("/search", response_class=HTMLResponse)
async def search(request: Request, keyword: str = Form(...)):
    """
    搜索接口

    流程：
    1. 并发爬取当当 + 豆瓣
    2. 入库
    3. 匹配比价
    4. 返回结果页
    """
    if not keyword or len(keyword.strip()) < 1:
        return templates.TemplateResponse(request, "index.html", {
            "error": "请输入搜索关键词",
        })

    keyword = keyword.strip()
    logger.info("开始搜索: %s", keyword)

    # 并发爬取
    loop = asyncio.get_event_loop()
    dd_future = loop.run_in_executor(executor, lambda: search_dangdang(keyword, 30))
    db_future = loop.run_in_executor(executor, lambda: search_douban(keyword, 30))

    dd_products, db_books = await asyncio.gather(dd_future, db_future)

    # 入库
    dd_count = batch_insert(dd_products) if dd_products else 0
    db_count = batch_insert(db_books) if db_books else 0
    logger.info("入库: 当当 %d 条, 豆瓣 %d 条", dd_count, db_count)

    # 匹配比价
    matches = match_products(dd_products, db_books, threshold=0.4)

    # 也查询数据库中已有的比价结果
    existing = get_comparison_result(keyword)

    return templates.TemplateResponse(request, "result.html", {
        "keyword": keyword,
        "dd_count": len(dd_products),
        "db_count": len(db_books),
        "matches": matches,
        "existing": existing,
    })


@app.get("/compare/{keyword}")
async def compare(request: Request, keyword: str):
    """查看某关键词的历史比价结果"""
    results = get_comparison_result(keyword)
    stats = get_crawl_stats()
    return templates.TemplateResponse(request, "result.html", {
        "keyword": keyword,
        "dd_count": 0,
        "db_count": 0,
        "matches": results,
        "existing": results,
        "stats": stats,
    })


@app.get("/products")
async def products(request: Request, keyword: str = None):
    """查看所有已采集的商品"""
    prods = search_products(keyword) if keyword else search_products(limit=100)
    stats = get_crawl_stats()
    return templates.TemplateResponse(request, "products.html", {
        "products": prods,
        "keyword": keyword,
        "stats": stats,
    })


@app.get("/api/search")
async def api_search(keyword: str):
    """
    纯 JSON API — 搜索并返回结果

    用于前端 AJAX 调用
    """
    dd_products, db_books = await asyncio.gather(
        asyncio.get_event_loop().run_in_executor(
            executor, lambda: search_dangdang(keyword, 30)),
        asyncio.get_event_loop().run_in_executor(
            executor, lambda: search_douban(keyword, 30)),
    )

    dd_count = batch_insert(dd_products) if dd_products else 0
    db_count = batch_insert(db_books) if db_books else 0
    matches = match_products(dd_products, db_books, threshold=0.4)

    return {
        "keyword": keyword,
        "dangdang_count": dd_count,
        "douban_count": db_count,
        "matches": [
            {
                "title": m["title"],
                "similarity": m["similarity"],
                "dangdang": m["dangdang"],
                "douban": m["douban"],
            }
            for m in matches
        ],
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8081)
