"""
AI 分析模块
调用 DeepSeek API 分析财经资讯对市场的潜在影响
"""

import asyncio
import json
import logging
import os
from datetime import datetime, timezone, timedelta

import httpx
import aiosqlite

from database import DB_PATH

logger = logging.getLogger(__name__)

# ── DeepSeek API 配置 ──────────────────────────────────────
# API Key：通过环境变量 DEEPSEEK_API_KEY 设置
# 本地开发：创建 .env 文件写入 DEEPSEEK_API_KEY=your_key
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_API_URL = "https://api.deepseek.com/v1/chat/completions"
DEEPSEEK_MODEL = "deepseek-chat"

TZ_BEIJING = timezone(timedelta(hours=8))


def beijing_now():
    return datetime.now(TZ_BEIJING).strftime("%Y-%m-%d %H:%M:%S")


# ── AI 分析 Prompt ─────────────────────────────────────────
# 要求模型以 JSON 格式输出，方便程序解析
ANALYSIS_SYSTEM_PROMPT = """\
你是一位资深金融分析师，擅长分析全球财经事件对各类资产的影响。

分析要求：
- 客观、专业、简明扼要
- 考虑事件的短期和中期影响
- 从多角度评估（政策面、资金面、情绪面）
- 分析结果始终使用中文输出（面向中国投资者）
- 对于中文新闻，板块和资产名称保持中文原文

请始终以 JSON 格式回复。"""

ANALYSIS_USER_PROMPT = """\
请分析以下财经新闻的市场影响，并以 JSON 格式输出：

【新闻标题】：{title}
【新闻摘要】：{summary}
【来源】：{source_name}

JSON 输出格式（严格遵守，不要输出其他内容）：
{{
  "impact_title": "一句话概括影响，不超过30字",
  "impact_detail": "详细分析2-3句话，说明影响的逻辑和原因",
  "bullish_assets": ["利好板块1", "利好板块2"],
  "bearish_assets": ["利空板块1", "利空板块2"],
  "affected_assets": ["资产类别1", "资产类别2", "资产类别3"],
  "sentiment": "positive 或 negative 或 neutral",
  "impact_level": "high 或 medium 或 low",
  "heat_score": 5
}}

要点说明：
- impact_title：简洁有力，如"中东局势缓和，油价承压"或"SpaceX上市提振美股科技板块"
- impact_detail：说明因果关系，为投资者提供判断依据
- bullish_assets：明确列出受此事件**利好**的资产/板块（没有则为空数组[]），从以下范围选择：A股、港股、美股、欧股、日股、黄金、原油、美元、人民币、国债、比特币、半导体、新能源、金融、消费、医药、科技、军工、地产、农业
- bearish_assets：明确列出受此事件**利空**的资产/板块（没有则为空数组[]），范围同上
- affected_assets：所有受影响的资产/板块（利好+利空的合集），2-4个
- sentiment：整体影响方向 — positive（利好为主）、negative（利空为主）、neutral（中性）
- impact_level：对股市的实际影响程度 — high（重大影响）、medium（中等影响）、low（影响很小）
- heat_score：资讯热度 1-10。10分=全球头条级，5分=行业重要新闻，1分=花边新闻"""



# ── 核心：调用 DeepSeek API 分析单条资讯 ────────────────────


async def call_deepseek(title: str, summary: str, source_name: str) -> dict:
    """
    调用 DeepSeek API 分析资讯
    返回解析后的 dict: {impact_title, impact_detail, affected_assets, sentiment}
    失败时返回 None
    """
    user_prompt = ANALYSIS_USER_PROMPT.format(
        title=title,
        summary=summary or "（暂无摘要）",
        source_name=source_name,
    )

    async with httpx.AsyncClient(timeout=60.0) as client:
        try:
            response = await client.post(
                DEEPSEEK_API_URL,
                headers={
                    "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": DEEPSEEK_MODEL,
                    "messages": [
                        {"role": "system", "content": ANALYSIS_SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.3,  # 低温度保证输出稳定
                    "max_tokens": 600,
                    "response_format": {"type": "json_object"},
                },
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as e:
            logger.error(f"DeepSeek API HTTP {e.response.status_code}: {e.response.text[:200]}")
            return None
        except Exception as e:
            logger.error(f"DeepSeek API 连接失败: {e}")
            return None

    data = response.json()

    # 提取模型回复内容
    if "choices" not in data or not data["choices"]:
        logger.error(f"DeepSeek 返回无 choices: {data}")
        return None

    content = data["choices"][0]["message"]["content"]

    # 解析 JSON
    try:
        result = json.loads(content)
    except json.JSONDecodeError:
        # 尝试从文本中提取 JSON（部分模型可能在 JSON 外套 markdown 标记）
        import re

        match = re.search(r"\{.*\}", content, re.DOTALL)
        if match:
            try:
                result = json.loads(match.group())
            except json.JSONDecodeError:
                logger.error(f"JSON 解析失败: {content[:200]}")
                return None
        else:
            logger.error(f"未找到 JSON: {content[:200]}")
            return None

    # 验证必填字段
    required = ["impact_title", "impact_detail", "affected_assets", "sentiment"]
    for field in required:
        if field not in result:
            result[field] = "" if field != "affected_assets" else []

    # 确保 bullish_assets / bearish_assets 存在
    for key in ("bullish_assets", "bearish_assets"):
        if key not in result or not isinstance(result[key], list):
            result[key] = []

    # 标准化 sentiment
    sentiment = result.get("sentiment", "neutral").lower()
    if sentiment not in ("positive", "negative", "neutral"):
        sentiment = "neutral"
    result["sentiment"] = sentiment

    # 标准化 impact_level
    impact_level = result.get("impact_level", "medium").lower()
    if impact_level not in ("high", "medium", "low"):
        impact_level = "medium"
    result["impact_level"] = impact_level

    # 标准化 heat_score（确保是 1-10 的整数）
    try:
        heat = int(result.get("heat_score", 5))
        result["heat_score"] = max(1, min(10, heat))
    except (ValueError, TypeError):
        result["heat_score"] = 5

    return result


# ── 数据库操作 ──────────────────────────────────────────────


async def save_analysis(news_id: int, analysis: dict) -> bool:
    """
    将分析结果存入数据库
    使用 INSERT OR REPLACE 处理重复分析（覆盖旧结果）
    """
    db = await aiosqlite.connect(DB_PATH)
    try:
        await db.execute(
            """
            INSERT OR REPLACE INTO analysis
                (news_id, impact_title, impact_detail, affected_assets,
                 bullish_assets, bearish_assets,
                 sentiment, impact_level, heat_score, analyzed_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                news_id,
                analysis["impact_title"],
                analysis["impact_detail"],
                json.dumps(analysis["affected_assets"], ensure_ascii=False),
                json.dumps(analysis.get("bullish_assets", []), ensure_ascii=False),
                json.dumps(analysis.get("bearish_assets", []), ensure_ascii=False),
                analysis["sentiment"],
                analysis.get("impact_level", "medium"),
                analysis.get("heat_score", 5),
                beijing_now(),
            ),
        )
        await db.commit()
        return True
    except Exception as e:
        logger.error(f"保存分析结果失败 [id={news_id}]: {e}")
        return False
    finally:
        await db.close()


async def analyze_and_save(news_id: int, title: str, summary: str, source_name: str) -> dict | None:
    """
    分析单条资讯并保存结果
    → 成功返回 analysis dict，失败返回 None
    """
    analysis = await call_deepseek(title, summary, source_name)
    if analysis is None:
        return None

    ok = await save_analysis(news_id, analysis)
    if not ok:
        return None

    return analysis


# ── 批量分析 ────────────────────────────────────────────────


async def get_unanalyzed_news(limit: int = 20) -> list[dict]:
    """查找尚未分析的资讯（按发布时间倒序）"""
    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = aiosqlite.Row
    try:
        rows = await db.execute_fetchall(
            """
            SELECT n.id, n.title, n.summary, n.source_name
            FROM news n
            LEFT JOIN analysis a ON a.news_id = n.id
            WHERE a.news_id IS NULL
            ORDER BY n.published_at DESC
            LIMIT ?
            """,
            (limit,),
        )
        return [dict(row) for row in rows]
    finally:
        await db.close()


async def count_unanalyzed() -> int:
    """查询未分析的资讯数量"""
    db = await aiosqlite.connect(DB_PATH)
    try:
        cursor = await db.execute(
            """
            SELECT COUNT(*) FROM news n
            LEFT JOIN analysis a ON a.news_id = n.id
            WHERE a.news_id IS NULL
            """
        )
        row = await cursor.fetchone()
        return row[0] if row else 0
    finally:
        await db.close()


async def count_analyzed() -> int:
    """查询已分析的资讯数量"""
    db = await aiosqlite.connect(DB_PATH)
    try:
        cursor = await db.execute("SELECT COUNT(*) FROM analysis")
        row = await cursor.fetchone()
        return row[0] if row else 0
    finally:
        await db.close()


async def batch_analyze(limit: int = 20) -> dict:
    """
    批量分析未分析的资讯
    - limit: 本轮分析的数量上限
    - 每条分析间隔 0.5 秒，避免 API 限流
    返回: {total, analyzed, failed, message}
    """
    items = await get_unanalyzed_news(limit)

    if not items:
        return {
            "total": 0,
            "analyzed": 0,
            "failed": 0,
            "message": "所有资讯已分析完毕 ✅",
        }

    total = len(items)
    analyzed = 0
    failed = 0

    for i, item in enumerate(items):
        news_id = item["id"]
        title_preview = item["title"][:40]
        logger.info(f"[{i+1}/{total}] 分析中: {title_preview}...")

        result = await analyze_and_save(
            news_id,
            item["title"],
            item.get("summary", ""),
            item.get("source_name", ""),
        )

        if result:
            analyzed += 1
            logger.info(
                f"  [OK] {result.get('sentiment', '?')} - {result.get('impact_title', '')[:40]}"
            )
        else:
            failed += 1
            logger.warning(f"  [失败] 分析失败")

        # 避免 API 限流
        if i < total - 1:
            await asyncio.sleep(0.5)

    return {
        "total": total,
        "analyzed": analyzed,
        "failed": failed,
        "message": f"分析完成：{analyzed} 成功 / {failed} 失败（共 {total} 条）",
    }


# ── 单条分析入口（用于手动触发） ────────────────────────────


async def analyze_single_news(news_id: int) -> dict | None:
    """
    分析指定 ID 的资讯（即使已有分析也会覆盖）
    """
    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = aiosqlite.Row
    try:
        rows = await db.execute_fetchall(
            "SELECT id, title, summary, source_name FROM news WHERE id = ?",
            (news_id,),
        )
        if not rows:
            logger.warning(f"资讯 [id={news_id}] 不存在")
            return None

        row = dict(rows[0])
    finally:
        await db.close()

    return await analyze_and_save(
        row["id"], row["title"], row.get("summary", ""), row.get("source_name", "")
    )
