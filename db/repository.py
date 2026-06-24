"""
数据库层 — SQLite 操作

表结构：
- products: 商品主表（每个来源的商品独立一行）
- price_comparison: 比价结果视图（通过标题模糊匹配跨平台商品）
"""
import sqlite3
from pathlib import Path
from typing import Optional

import config


def get_connection() -> sqlite3.Connection:
    """获取数据库连接"""
    db_path = Path(config.DATABASE_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row  # 支持 dict-like 访问
    return conn


def init_db():
    """初始化数据库表"""
    conn = get_connection()
    cursor = conn.cursor()

    # 商品表 — 每条记录代表一个来源的一个商品
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT NOT NULL,          -- 'dangdang' | 'douban'
            title TEXT NOT NULL,           -- 标题
            author TEXT DEFAULT '',        -- 作者（豆瓣有，当当可能没有）
            publisher TEXT DEFAULT '',     -- 出版社
            price REAL,                    -- 价格（折后价）
            original_price REAL,           -- 原价/定价
            rating REAL,                   -- 评分（豆瓣）
            rating_count INTEGER,          -- 评价数（豆瓣）或评论数（当当）
            image_url TEXT DEFAULT '',     -- 封面图 URL
            detail_url TEXT DEFAULT '',     -- 商品详情页链接
            crawl_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(source, title, detail_url)
        )
    """)

    # 索引 — 加速按标题搜索
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_products_title
        ON products(title)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_products_source
        ON products(source)
    """)

    conn.commit()
    conn.close()


def insert_product(product: dict) -> bool:
    """
    插入一条商品记录，遇到重复则跳过（UPSERT）

    product 字典字段对应 products 表的列
    返回 True 表示插入成功，False 表示重复跳过
    """
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT OR IGNORE INTO products
            (source, title, author, publisher, price, original_price,
             rating, rating_count, image_url, detail_url)
            VALUES
            (:source, :title, :author, :publisher, :price, :original_price,
             :rating, :rating_count, :image_url, :detail_url)
        """, product)
        conn.commit()
        return cursor.rowcount > 0
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()


def batch_insert(products: list[dict]) -> int:
    """批量插入商品，返回实际插入的数量"""
    count = 0
    for p in products:
        if insert_product(p):
            count += 1
    return count


def get_products_by_source(source: str, limit: int = 50) -> list[dict]:
    """按来源获取最近的商品"""
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM products WHERE source = ? ORDER BY crawl_time DESC LIMIT ?",
        (source, limit),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def search_products(keyword: str = None, source: Optional[str] = None, limit: int = 50) -> list[dict]:
    """
    按关键词搜索商品

    keyword 为 None 时返回所有商品
    source 可选：'dangdang' | 'douban' | None（全部来源）
    """
    conn = get_connection()
    if source:
        if keyword:
            rows = conn.execute(
                "SELECT * FROM products WHERE title LIKE ? AND source = ? ORDER BY crawl_time DESC LIMIT ?",
                (f"%{keyword}%", source, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM products WHERE source = ? ORDER BY crawl_time DESC LIMIT ?",
                (source, limit),
            ).fetchall()
    else:
        if keyword:
            rows = conn.execute(
                "SELECT * FROM products WHERE title LIKE ? ORDER BY crawl_time DESC LIMIT ?",
                (f"%{keyword}%", limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM products ORDER BY crawl_time DESC LIMIT ?",
                (limit,),
            ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_comparison_result(keyword: str) -> list[dict]:
    """
    获取某关键词的比价结果

    逻辑：找到所有包含该关键词的商品，按标题分组，
    同一标题（模糊匹配）的不同来源商品归为一组
    """
    conn = get_connection()
    # 先拿到所有匹配的商品
    rows = conn.execute(
        "SELECT * FROM products WHERE title LIKE ? ORDER BY price ASC",
        (f"%{keyword}%",),
    ).fetchall()
    conn.close()

    if not rows:
        return []

    # 按标题归组（简单策略：完全相同标题归一组）
    groups: dict[str, list[dict]] = {}
    for row in rows:
        item = dict(row)
        # 用标题做 key，去掉标点空格
        key = _normalize_title(item["title"])
        if key not in groups:
            groups[key] = []
        groups[key].append(item)

    # 过滤出多来源的商品组（真正的比价）
    comparison = []
    for key, items in groups.items():
        sources = set(i["source"] for i in items)
        if len(sources) > 1:
            comparison.append({
                "title": items[0]["title"],
                "items": items,
                "best_price": min(i["price"] or 999 for i in items),
                "best_source": min(items, key=lambda x: x["price"] or 999)["source"],
            })

    return comparison


def get_crawl_stats() -> dict:
    """获取爬虫统计信息"""
    conn = get_connection()
    total = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    dd_count = conn.execute("SELECT COUNT(*) FROM products WHERE source='dangdang'").fetchone()[0]
    db_count = conn.execute("SELECT COUNT(*) FROM products WHERE source='douban'").fetchone()[0]
    conn.close()
    return {
        "total": total,
        "dangdang": dd_count,
        "douban": db_count,
    }


def _normalize_title(title: str) -> str:
    """规范化标题用于分组"""
    import re
    return re.sub(r"[^\w一-鿿]", "", title.lower())
