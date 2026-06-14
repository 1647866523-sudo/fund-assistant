"""
新闻抓取模块
从多个免费 RSS 源抓取全球财经资讯，去重后存入数据库
"""

import asyncio
import json
import logging
import re
from datetime import datetime, timezone, timedelta

import feedparser
import httpx
import aiosqlite

from database import DB_PATH

logger = logging.getLogger(__name__)

# ── 北京时间 ────────────────────────────────────────────────
TZ_BEIJING = timezone(timedelta(hours=8))


def beijing_now():
    """返回北京时间当前时刻的 ISO 字符串"""
    return datetime.now(TZ_BEIJING).strftime("%Y-%m-%d %H:%M:%S")


# ── RSS 源配置 ──────────────────────────────────────────────
# 每个源包含：name（来源名称）、url（地址）、lang（语言）、type（rss/json_api）
RSS_SOURCES = [
    # ✅ 已验证可用 — 英文 RSS
    {
        "name": "CNBC Top News",
        "url": "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114",
        "lang": "en",
        "type": "rss",
    },
    {
        "name": "MarketWatch",
        "url": "https://feeds.content.dowjones.io/public/rss/mw_topstories",
        "lang": "en",
        "type": "rss",
    },
    # ⚠️ 以下源暂不可用（403/404/被墙），保留备用
    # {"name": "Yahoo Finance", "url": "https://finance.yahoo.com/news/rssindex", "lang": "en", "type": "rss"},
    # {"name": "Reuters", "url": "https://www.reutersagency.com/feed/", "lang": "en", "type": "rss"},
    # {"name": "Google News Business", "url": "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB", "lang": "en", "type": "rss"},
    # {"name": "Investing.com", "url": "https://www.investing.com/rss/news.rss", "lang": "en", "type": "rss"},
]

# ── 中文 JSON API 数据源（东方财富 7x24 快讯）─────────────────
# 免费、无需注册、无需 Key，直接返回 JSON 格式财经快讯
JSON_API_SOURCES = [
    {
        "name": "东方财富 7x24",
        "url": "https://newsapi.eastmoney.com/kuaixun/v1/getlist_102_ajaxResult_50_1_.html",
        "lang": "zh",
        "type": "json_api",
    },
    {
        "name": "东方财富 7x24 (P2)",
        "url": "https://newsapi.eastmoney.com/kuaixun/v1/getlist_102_ajaxResult_50_2_.html",
        "lang": "zh",
        "type": "json_api",
    },
]

# ── RSSHub 中文财经路由（多实例容错）─────────────────────────
# RSSHub 是开源 RSS 生成器，将中文财经网站转为 RSS 格式
# 公共实例可能不稳定或缺少路由，抓取失败自动跳过
RSSHUB_BASE_URLS = [
    "https://rsshub.rssforever.com",
    "https://rsshub.pseudoyu.com",
    "https://rss.peachyjoy.top",
]

RSSHUB_ROUTES = [
    ("财联社 电报", "/cls/telegraph/"),
    ("金十数据 快讯", "/jin10/"),
    ("格隆汇 7x24", "/gelonghui/live"),
    ("汇通网 7x24", "/fx678/kx"),
]

RSSHUB_SOURCES = []
for route_name, route_path in RSSHUB_ROUTES:
    for base_url in RSSHUB_BASE_URLS:
        RSSHUB_SOURCES.append({
            "name": route_name,
            "url": f"{base_url}{route_path}",
            "lang": "zh",
            "type": "rss",
        })

# ── 合并所有数据源 ──────────────────────────────────────────
ALL_SOURCES = RSS_SOURCES + JSON_API_SOURCES + RSSHUB_SOURCES

# ── 文本清理 ────────────────────────────────────────────────


def clean_html(raw_html):
    """去掉 HTML 标签，保留纯文本"""
    if not raw_html:
        return ""
    clean = re.sub(r"<[^>]*>", " ", raw_html)
    clean = re.sub(r"\s+", " ", clean)
    return clean.strip()


def truncate(text, max_len=500):
    """截断文本到指定长度，超出加省略号"""
    if not text:
        return ""
    if len(text) <= max_len:
        return text
    return text[:max_len].rsplit(" ", 1)[0] + "…"


# ── RSS 抓取核心 ────────────────────────────────────────────


async def fetch_single_rss(source: dict, client: httpx.AsyncClient) -> list[dict]:
    """
    抓取并解析单个 RSS 源
    返回该源的所有资讯条目列表，每条为 dict：
    {title, summary, source_name, source_url, published_at}
    抓取失败时返回空列表（不抛异常，保证其他源继续）
    """
    name = source["name"]
    url = source["url"]

    try:
        response = await client.get(url, follow_redirects=True, timeout=15.0)
        response.raise_for_status()
    except httpx.HTTPStatusError as e:
        logger.warning(f"[{name}] HTTP {e.response.status_code}，跳过")
        return []
    except Exception as e:
        logger.warning(f"[{name}] 请求失败: {e}")
        return []

    # feedparser 是同步库，放到线程池中运行
    loop = asyncio.get_running_loop()
    feed = await loop.run_in_executor(None, feedparser.parse, response.text)

    if not feed.entries:
        logger.warning(f"[{name}] 无条目（可能 RSS 源已失效）")
        return []

    items = []
    for entry in feed.entries:
        # 标题
        title = getattr(entry, "title", "") or ""
        title = clean_html(title.strip())

        # 跳过无标题的条目
        if not title:
            continue

        # 摘要
        summary = getattr(entry, "summary", "") or getattr(entry, "description", "") or ""
        summary = clean_html(summary)
        summary = truncate(summary, 500)

        # 原文链接（用于去重）
        link = getattr(entry, "link", "") or ""

        # 发布时间
        published_at = None
        if hasattr(entry, "published_parsed") and entry.published_parsed:
            try:
                published_at = datetime(*entry.published_parsed[:6]).strftime(
                    "%Y-%m-%d %H:%M:%S"
                )
            except (ValueError, TypeError):
                pass
        if not published_at and hasattr(entry, "published"):
            try:
                parsed = feedparser._parse_date(entry.published)
                if parsed:
                    published_at = datetime(*parsed[:6]).strftime(
                        "%Y-%m-%d %H:%M:%S"
                    )
            except Exception:
                pass
        if not published_at:
            # 没有时间则用当前时间
            published_at = beijing_now()

        items.append(
            {
                "title": title,
                "summary": summary,
                "source_name": name,
                "source_url": link,
                "published_at": published_at,
            }
        )

    logger.info(f"[{name}] 抓取到 {len(items)} 条资讯")
    return items


# ── JSON API 抓取（东方财富 7x24 等）─────────────────────────


async def fetch_json_api(source: dict, client: httpx.AsyncClient) -> list[dict]:
    """
    从 JSON API 抓取财经资讯（东方财富 7x24 快讯）
    响应格式为 JS-wrapped JSON：var ajaxResult={...}
    返回格式与 fetch_single_rss() 一致：
    {title, summary, source_name, source_url, published_at}
    抓取失败时返回空列表（不抛异常，保证其他源继续）
    """
    name = source["name"]
    url = source["url"]

    try:
        response = await client.get(url, follow_redirects=True, timeout=15.0)
        response.raise_for_status()
    except httpx.HTTPStatusError as e:
        logger.warning(f"[{name}] HTTP {e.response.status_code}，跳过")
        return []
    except Exception as e:
        logger.warning(f"[{name}] 请求失败: {e}")
        return []

    # 东方财富 API 返回 "var ajaxResult={...}" 格式，提取 JSON 部分
    text = response.text
    match = re.search(r"ajaxResult\s*=\s*(\{.*\})", text, re.DOTALL)
    if not match:
        logger.warning(f"[{name}] 响应格式异常（未找到 ajaxResult）")
        return []

    try:
        data = json.loads(match.group(1))
    except json.JSONDecodeError as e:
        logger.warning(f"[{name}] JSON 解析失败: {e}")
        return []

    lives_list = data.get("LivesList") or []

    items = []
    for entry in lives_list:
        title = (entry.get("title") or "").strip()
        if not title:
            continue

        # 摘要：去掉开头的【标签】前缀
        summary = entry.get("digest") or ""
        summary = re.sub(r"^【[^】]*】\s*", "", summary).strip()
        summary = truncate(summary, 500)

        # 原文链接（用于去重）
        link = entry.get("url_unique") or entry.get("url_w") or ""

        # 发布时间
        published_at = entry.get("showtime") or beijing_now()

        items.append(
            {
                "title": title,
                "summary": summary,
                "source_name": name,
                "source_url": link,
                "published_at": published_at,
            }
        )

    logger.info(f"[{name}] 抓取到 {len(items)} 条资讯")
    return items


async def fetch_all_sources() -> list[dict]:
    """
    并发抓取所有数据源（RSS + JSON API），合并去重后返回
    根据 source.type 自动分发到对应抓取函数
    """
    all_items = []

    async with httpx.AsyncClient(
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/125.0.0.0 Safari/537.36"
            )
        }
    ) as client:
        # 根据 source.type 分发到对应抓取函数
        tasks = []
        for source in ALL_SOURCES:
            if source.get("type") == "json_api":
                tasks.append(fetch_json_api(source, client))
            else:
                tasks.append(fetch_single_rss(source, client))

        results = await asyncio.gather(*tasks, return_exceptions=True)

        for source, result in zip(ALL_SOURCES, results):
            if isinstance(result, Exception):
                logger.warning(f"[{source['name']}] 异常: {result}")
            else:
                all_items.extend(result)

    # ── 去重：按 source_url 去重，保留首次出现的 ─────────
    seen = set()
    unique_items = []
    for item in all_items:
        url = item["source_url"]
        if url and url not in seen:
            seen.add(url)
            unique_items.append(item)

    logger.info(f"总计 {len(all_items)} 条 -> 去重后 {len(unique_items)} 条")
    return unique_items


# ── 数据库操作 ──────────────────────────────────────────────


async def save_news_to_db(items: list[dict]) -> int:
    """
    将资讯列表存入数据库，自动跳过已存在的 URL
    返回新增的条数
    """
    if not items:
        return 0

    inserted = 0
    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = aiosqlite.Row
    try:
        await db.execute("BEGIN")
        for item in items:
            try:
                await db.execute(
                    """
                    INSERT OR IGNORE INTO news (title, summary, source_name, source_url, published_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        item["title"],
                        item["summary"],
                        item["source_name"],
                        item["source_url"],
                        item["published_at"],
                    ),
                )
                if db.total_changes > inserted:
                    inserted = db.total_changes
            except Exception as e:
                logger.warning(f"插入失败 [{item['title'][:30]}]: {e}")
        await db.commit()
    except Exception as e:
        await db.rollback()
        logger.error(f"数据库写入失败: {e}")
        raise
    finally:
        await db.close()

    logger.info(f"数据库：新增 {inserted} 条资讯")
    return inserted


async def get_news_from_db(
    date_str: str | None = None,
    limit: int = 30,
    sort: str = "time",
) -> list[dict]:
    """
    从数据库读取资讯列表
    - date_str: 可选日期过滤 (YYYY-MM-DD)
    - limit: 返回条数上限
    - sort: "time"(按时间) 或 "heat"(按热度，需已有分析结果)
    """
    if sort == "heat":
        order_clause = "COALESCE(a.heat_score, 0) DESC, n.published_at DESC"
    else:
        order_clause = "n.published_at DESC"

    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = aiosqlite.Row
    try:
        if date_str:
            rows = await db.execute_fetchall(
                f"""
                SELECT n.id, n.title, n.summary, n.source_name, n.source_url,
                       n.published_at, n.fetched_at,
                       a.impact_title, a.sentiment, a.impact_level, a.heat_score
                FROM news n
                LEFT JOIN analysis a ON a.news_id = n.id
                WHERE date(n.fetched_at) = ?
                ORDER BY {order_clause}
                LIMIT ?
                """,
                (date_str, limit),
            )
        else:
            rows = await db.execute_fetchall(
                f"""
                SELECT n.id, n.title, n.summary, n.source_name, n.source_url,
                       n.published_at, n.fetched_at,
                       a.impact_title, a.sentiment, a.impact_level, a.heat_score
                FROM news n
                LEFT JOIN analysis a ON a.news_id = n.id
                ORDER BY {order_clause}
                LIMIT ?
                """,
                (limit,),
            )
        return [dict(row) for row in rows]
    finally:
        await db.close()


async def search_news(
    keyword: str,
    limit: int = 30,
    sort: str = "time",
) -> list[dict]:
    """
    通过关键词搜索资讯（标题 + 摘要 + AI 分析内容模糊匹配）
    - keyword: 搜索关键词（支持中英文）
    - limit: 返回条数上限
    - sort: "time" 或 "heat"
    """
    if sort == "heat":
        order_clause = "COALESCE(a.heat_score, 0) DESC, n.published_at DESC"
    else:
        order_clause = "n.published_at DESC"

    # 将关键词按空格拆分为多个词，全部需要匹配
    terms = keyword.strip().split()
    if not terms:
        return await get_news_from_db(limit=limit, sort=sort)

    # 构建 LIKE 条件：标题 + 摘要 + AI 分析标题 + AI 详细分析 + 受影响资产
    like_clauses = []
    params = []
    for term in terms:
        like_clauses.append(
            "(n.title LIKE ? OR n.summary LIKE ?"
            " OR a.impact_title LIKE ? OR a.impact_detail LIKE ?"
            " OR a.affected_assets LIKE ? OR a.bullish_assets LIKE ?"
            " OR a.bearish_assets LIKE ?)"
        )
        params.extend([f"%{term}%", f"%{term}%", f"%{term}%", f"%{term}%", f"%{term}%", f"%{term}%", f"%{term}%"])

    where_clause = " AND ".join(like_clauses)

    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = aiosqlite.Row
    try:
        rows = await db.execute_fetchall(
            f"""
            SELECT n.id, n.title, n.summary, n.source_name, n.source_url,
                   n.published_at, n.fetched_at,
                   a.impact_title, a.sentiment, a.impact_level, a.heat_score
            FROM news n
            LEFT JOIN analysis a ON a.news_id = n.id
            WHERE {where_clause}
            ORDER BY {order_clause}
            LIMIT ?
            """,
            (*params, limit),
        )
        return [dict(row) for row in rows]
    finally:
        await db.close()


async def sync_fts():
    """同步全文搜索索引（将现有数据写入 FTS 表）"""
    db = await aiosqlite.connect(DB_PATH)
    try:
        # 重建 FTS 索引
        await db.execute("DELETE FROM news_fts")
        await db.execute(
            "INSERT INTO news_fts(rowid, title, summary) SELECT id, title, COALESCE(summary,'') FROM news"
        )
        await db.commit()
        logger.info("FTS 索引已同步")
    except Exception as e:
        logger.warning(f"FTS 同步失败（可能表不存在）: {e}")
    finally:
        await db.close()


async def get_news_detail_from_db(news_id: int) -> dict | None:
    """从数据库读取单条资讯详情（含 AI 分析）"""
    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = aiosqlite.Row
    try:
        row = await db.execute_fetchall(
            """
            SELECT n.*, a.impact_title, a.impact_detail, a.affected_assets,
                   a.sentiment, a.impact_level, a.heat_score,
                   a.bullish_assets, a.bearish_assets, a.analyzed_at
            FROM news n
            LEFT JOIN analysis a ON a.news_id = n.id
            WHERE n.id = ?
            """,
            (news_id,),
        )
        if row:
            return dict(row[0])
        return None
    finally:
        await db.close()


async def refresh_news() -> dict:
    """
    执行完整刷新流程：抓取 → 去重 → 入库
    返回本次刷新结果摘要
    """
    logger.info("── 开始刷新资讯 ──")
    items = await fetch_all_sources()
    if not items:
        logger.warning("未抓到任何资讯")
        return {"fetched": 0, "inserted": 0, "message": "未抓到任何资讯"}

    inserted = await save_news_to_db(items)
    logger.info(f"── 刷新完成：抓取 {len(items)} 条，新增 {inserted} 条 ──")
    return {
        "fetched": len(items),
        "inserted": inserted,
        "message": f"抓取 {len(items)} 条，新增 {inserted} 条",
    }


# ── 数据库总数查询 ──────────────────────────────────────────


async def count_news() -> int:
    """查询数据库中资讯总数"""
    db = await aiosqlite.connect(DB_PATH)
    try:
        cursor = await db.execute("SELECT COUNT(*) FROM news")
        row = await cursor.fetchone()
        return row[0] if row else 0
    finally:
        await db.close()
