"""
基金助手 — FastAPI 应用入口
提供 REST API、定时任务和静态文件服务
"""

import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone, timedelta

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from database import init_db
from news_fetcher import (
    get_news_from_db,
    get_news_detail_from_db,
    search_news,
    refresh_news,
    sync_fts,
    count_news,
)
from ai_analyzer import (
    batch_analyze,
    analyze_single_news,
    count_analyzed,
    count_unanalyzed,
)

# ── 北京时间 ──────────────────────────────────────────────
TZ_BEIJING = timezone(timedelta(hours=8))

# ── 定时任务调度器 ────────────────────────────────────────
scheduler = AsyncIOScheduler()


async def daily_job():
    """
    每日定时任务（默认 09:00 执行）：
    1. 抓取 RSS → 去重 → 入库
    2. 对新增资讯自动跑 AI 分析
    """
    print(f"[定时任务] {datetime.now(TZ_BEIJING).strftime('%H:%M:%S')} 开始每日刷新...")

    # 第一步：抓取资讯
    refresh_result = await refresh_news()
    print(f"[定时任务] [新闻] {refresh_result['message']}")

    # 第二步：分析未分析的资讯
    if refresh_result["inserted"] > 0:
        analyze_result = await batch_analyze(limit=refresh_result["inserted"])
        print(f"[定时任务] [分析] {analyze_result['message']}")
    else:
        # 即使没有新增，也补分析之前未分析的
        unanalyzed = await count_unanalyzed()
        if unanalyzed > 0:
            analyze_result = await batch_analyze(limit=min(unanalyzed, 30))
            print(f"[定时任务] [补分析] {analyze_result['message']}")

    print(f"[定时任务] 每日任务完成")


# ── 应用生命周期 ──────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """FastAPI 生命周期管理"""
    print("[启动] 基金助手后端启动中...")

    # 初始化数据库
    await init_db()

    # 配置定时任务：每天北京时间 09:00 执行
    scheduler.add_job(
        daily_job,
        trigger=CronTrigger(hour=9, minute=0, timezone=TZ_BEIJING),
        id="daily_news_job",
        name="每日资讯抓取+分析",
        replace_existing=True,
    )
    scheduler.start()
    print("[定时任务] 已配置每天 09:00 自动抓取+分析")

    print("[就绪] 后端就绪，等待请求...")
    yield

    # 关闭
    scheduler.shutdown(wait=False)
    print("[关闭] 后端关闭")


# ── 创建 FastAPI 应用 ─────────────────────────────────────
app = FastAPI(
    title="基金助手 API",
    description="基金助手移动端 PWA 后端服务",
    version="0.5.0",
    lifespan=lifespan,
)

# CORS：开发阶段允许所有来源
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── 健康检查 ──────────────────────────────────────────────


@app.get("/api/health")
async def health_check():
    """健康检查接口：返回后端状态和统计数据"""
    news_total = await count_news()
    analyzed_total = await count_analyzed()
    unanalyzed_total = await count_unanalyzed()

    # 检查定时任务状态
    job = scheduler.get_job("daily_news_job")
    next_run = job.next_run_time.isoformat() if job and job.next_run_time else None

    return {
        "status": "ok",
        "version": "0.5.0",
        "news_total": news_total,
        "analyzed_total": analyzed_total,
        "unanalyzed_total": unanalyzed_total,
        "next_scheduled_job": next_run,
        "timestamp": datetime.now().isoformat(),
    }


# ── 资讯接口 ──────────────────────────────────────────────


@app.get("/api/news")
async def get_news(date: str | None = None, limit: int = 30, sort: str = "time"):
    """
    获取资讯列表
    - date: 可选日期 YYYY-MM-DD
    - limit: 返回条数上限，默认 30
    - sort: "time"(按时间倒序) 或 "heat"(按热度倒序)
    """
    rows = await get_news_from_db(date, limit, sort)
    news_list = []
    for row in rows:
        news_list.append(
            {
                "id": row["id"],
                "title": row["title"],
                "summary": row["summary"],
                "source_name": row["source_name"],
                "source_url": row["source_url"],
                "published_at": row["published_at"],
                "fetched_at": row["fetched_at"],
                "impact_title": row.get("impact_title"),
                "sentiment": row.get("sentiment"),
                "impact_level": row.get("impact_level"),
                "heat_score": row.get("heat_score"),
            }
        )
    return {
        "date": date or datetime.now().strftime("%Y-%m-%d"),
        "news": news_list,
        "total": len(news_list),
    }


@app.get("/api/news/search")
async def search_news_api(q: str = "", limit: int = 30, sort: str = "time"):
    """
    关键词搜索资讯
    - q: 搜索关键词（支持空格分隔多词）
    - limit: 返回条数上限
    - sort: "time" 或 "heat"
    """
    if not q.strip():
        return await get_news(date=None, limit=limit, sort=sort)

    rows = await search_news(q.strip(), limit, sort)
    news_list = []
    for row in rows:
        news_list.append(
            {
                "id": row["id"],
                "title": row["title"],
                "summary": row["summary"],
                "source_name": row["source_name"],
                "source_url": row["source_url"],
                "published_at": row["published_at"],
                "fetched_at": row["fetched_at"],
                "impact_title": row.get("impact_title"),
                "sentiment": row.get("sentiment"),
                "impact_level": row.get("impact_level"),
                "heat_score": row.get("heat_score"),
            }
        )
    return {
        "query": q.strip(),
        "news": news_list,
        "total": len(news_list),
    }


@app.get("/api/news/{news_id}")
async def get_news_detail(news_id: int):
    """获取单条资讯详情（含 AI 分析）"""
    detail = await get_news_detail_from_db(news_id)
    if detail is None:
        return {"error": "资讯不存在", "id": news_id}

    return {
        "id": detail["id"],
        "title": detail["title"],
        "summary": detail["summary"],
        "source_name": detail["source_name"],
        "source_url": detail["source_url"],
        "published_at": detail["published_at"],
        "fetched_at": detail["fetched_at"],
        "impact_level": detail.get("impact_level"),
        "heat_score": detail.get("heat_score"),
        "analysis": (
            {
                "impact_title": detail.get("impact_title"),
                "impact_detail": detail.get("impact_detail"),
                "affected_assets": detail.get("affected_assets"),
                "bullish_assets": detail.get("bullish_assets"),
                "bearish_assets": detail.get("bearish_assets"),
                "sentiment": detail.get("sentiment"),
                "impact_level": detail.get("impact_level"),
                "heat_score": detail.get("heat_score"),
                "analyzed_at": detail.get("analyzed_at"),
            }
            if detail.get("impact_title") or detail.get("impact_detail")
            else None
        ),
    }


@app.post("/api/news/refresh")
async def trigger_refresh():
    """手动触发资讯刷新：抓取 RSS → 去重 → 入库"""
    result = await refresh_news()
    return {
        "success": result["inserted"] > 0,
        **result,
    }


# ── AI 分析接口 ───────────────────────────────────────────


@app.get("/api/analyze/status")
async def get_analyze_status():
    """查询 AI 分析进度统计"""
    news_total = await count_news()
    analyzed = await count_analyzed()
    unanalyzed = await count_unanalyzed()
    return {
        "news_total": news_total,
        "analyzed": analyzed,
        "unanalyzed": unanalyzed,
        "progress_percent": round(analyzed / news_total * 100, 1) if news_total > 0 else 0,
    }


@app.post("/api/analyze/batch")
async def trigger_batch_analyze(limit: int = 20):
    """批量分析未分析的资讯（单次最多 50 条）"""
    limit = min(limit, 50)
    result = await batch_analyze(limit)
    return {
        "success": result["failed"] == 0,
        **result,
    }


@app.post("/api/analyze/{news_id}")
async def trigger_single_analyze(news_id: int):
    """分析指定 ID 的单条资讯"""
    result = await analyze_single_news(news_id)
    if result is None:
        return {"success": False, "message": "分析失败或资讯不存在"}
    return {
        "success": True,
        "news_id": news_id,
        "sentiment": result.get("sentiment"),
        "impact_title": result.get("impact_title"),
    }


# ── 设置接口 ──────────────────────────────────────────────


@app.get("/api/settings")
async def get_settings():
    """获取用户设置"""
    from database import DB_PATH
    import aiosqlite

    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = aiosqlite.Row
    try:
        rows = await db.execute_fetchall("SELECT key, value FROM settings")
        settings_dict = {}
        for row in rows:
            settings_dict[row["key"]] = row["value"]
        return {
            "push_enabled": settings_dict.get("push_enabled", "false") == "true",
            "push_time": settings_dict.get("push_time", "09:00"),
        }
    finally:
        await db.close()


@app.put("/api/settings")
async def update_settings(data: dict):
    """
    更新用户设置
    请求体: {"push_enabled": true, "push_time": "09:00"}
    """
    from database import DB_PATH
    import aiosqlite

    db = await aiosqlite.connect(DB_PATH)
    try:
        if "push_enabled" in data:
            value = "true" if data["push_enabled"] else "false"
            await db.execute(
                "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                ("push_enabled", value),
            )
        if "push_time" in data:
            await db.execute(
                "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                ("push_time", data["push_time"]),
            )
        await db.commit()

        # 如果推送时间变更，同时更新定时任务
        if "push_time" in data:
            new_time = data["push_time"]
            try:
                hour, minute = new_time.split(":")
                scheduler.reschedule_job(
                    "daily_news_job",
                    trigger=CronTrigger(
                        hour=int(hour), minute=int(minute), timezone=TZ_BEIJING
                    ),
                )
                print(f"[定时任务] 已更新为每天 {new_time} 执行")
            except Exception as e:
                print(f"[定时任务] 时间更新失败: {e}")

        return {"success": True}
    finally:
        await db.close()


# ── 静态文件服务 ──────────────────────────────────────────
src_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "src")
if os.path.isdir(src_dir):
    app.mount("/", StaticFiles(directory=src_dir, html=True), name="static")


# ── 直接运行入口 ──────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("PORT", 8000))
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=port,
        reload=False,  # 生产环境不使用热重载
    )
