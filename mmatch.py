"""
商品匹配模块

将不同来源的商品按标题相似度进行匹配，生成比价组。
简单策略：基于编辑距离（Levenshtein）计算标题相似度，
超过阈值的归为一组。
"""
import re


def normalize_title(title: str) -> str:
    """
    规范化标题：去除标点、空格、副标题等噪声

    例: "Python编程：从入门到实践" → "python编程从入门到实践"
    """
    # 小写
    t = title.lower()
    # 去除标点符号
    t = re.sub(r"[^\w一-鿿]", "", t)
    # 去除数字（版本号等）
    t = re.sub(r"\d+", "", t)
    return t.strip()


def jaccard_similarity(s1: str, s2: str, n: int = 2) -> float:
    """
    基于 n-gram 的 Jaccard 相似度

    Args:
        s1, s2: 两个已规范化的字符串
        n: n-gram 大小，默认 2（bigram）

    Returns:
        0.0 ~ 1.0，越接近 1 越相似
    """
    if not s1 or not s2:
        return 0.0

    # 中文字符串用字符级 bigram
    grams1 = set(_ngrams(s1, n))
    grams2 = set(_ngrams(s2, n))

    if not grams1 or not grams2:
        return 0.0

    intersection = len(grams1 & grams2)
    union = len(grams1 | grams2)
    return intersection / union if union > 0 else 0.0


def _ngrams(text: str, n: int) -> list[str]:
    """生成 n-gram 列表"""
    return [text[i:i + n] for i in range(len(text) - n + 1)]


def match_products(dd_products: list[dict], db_books: list[dict], threshold: float = 0.5) -> list[dict]:
    """
    匹配当当和豆瓣的商品/图书

    Args:
        dd_products: 当当网商品列表
        db_books: 豆瓣图书列表
        threshold: 相似度阈值，默认 0.5

    Returns:
        匹配结果列表，每项包含 title, dangdang, douban, similarity
    """
    matches = []
    used_dd = set()
    used_db = set()

    for i, dd in enumerate(dd_products):
        best_score = 0.0
        best_j = -1

        dd_norm = normalize_title(dd["title"])
        if not dd_norm:
            continue

        for j, db in enumerate(db_books):
            if j in used_db:
                continue
            db_norm = normalize_title(db["title"])
            if not db_norm:
                continue

            score = jaccard_similarity(dd_norm, db_norm)
            if score > best_score:
                best_score = score
                best_j = j

        if best_score >= threshold and best_j >= 0:
            matches.append({
                "title": dd["title"],
                "similarity": round(best_score, 3),
                "dangdang": dd,
                "douban": db_books[best_j],
            })
            used_dd.add(i)
            used_db.add(best_j)

    return matches


if __name__ == "__main__":
    # 简单测试
    dd_items = [
        {"title": "Python编程：从入门到实践（第2版）"},
        {"title": "流畅的Python"},
    ]
    db_items = [
        {"title": "Python编程从入门到实践"},
        {"title": "流畅的Python 第2版"},
        {"title": "Java核心技术"},
    ]
    results = match_products(dd_items, db_items)
    for r in results:
        print(f"  匹配度 {r['similarity']}: {r['title']}")
