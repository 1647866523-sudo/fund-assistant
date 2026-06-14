"""
数据库初始化模块
负责创建 SQLite 数据库和三张核心表
"""

import os
import aiosqlite

# 数据库文件路径：项目根目录下的 data/fund.db
DB_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
DB_PATH = os.path.join(DB_DIR, "fund.db")

# 建表 SQL（来自技术规范 v1.0）
CREATE_TABLES_SQL = """
-- 资讯表：存储从各数据源抓取的原始财经资讯
CREATE TABLE IF NOT EXISTS news (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,              -- 原始标题
    summary TEXT,                     -- 摘要
    source_name TEXT,                 -- 来源名称（如 Bloomberg、Reuters）
    source_url TEXT,                  -- 来源链接（用于去重）
    published_at TIMESTAMP,           -- 资讯原始发布时间
    fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,  -- 系统抓取时间
    UNIQUE(source_url)
);

-- AI 分析表：存储每条资讯的 AI 分析结果
CREATE TABLE IF NOT EXISTS analysis (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    news_id INTEGER UNIQUE,           -- 关联的资讯 ID（一对一）
    impact_title TEXT,                -- 影响概括（一句话，不超过30字）
    impact_detail TEXT,               -- 详细分析（2-3句话）
    affected_assets TEXT,             -- 受影响资产（JSON 数组字符串）
    sentiment TEXT,                   -- 整体情绪：positive / negative / neutral
    impact_level TEXT DEFAULT 'medium',  -- 对股市影响程度：high / medium / low
    heat_score INTEGER DEFAULT 5,     -- 资讯热度评分（1-10）
    bullish_assets TEXT,              -- 利好板块（JSON 数组）
    bearish_assets TEXT,              -- 利空板块（JSON 数组）
    analyzed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (news_id) REFERENCES news(id)
);

-- 设置表：存储用户偏好设置的键值对
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,             -- 设置键名
    value TEXT                        -- 设置值
);
"""


async def get_db():
    """
    获取数据库连接（异步上下文管理器）
    使用示例：
        async with await get_db() as db:
            ...
    """
    return aiosqlite.connect(DB_PATH)


async def init_db():
    """
    初始化数据库：创建目录 + 建表
    - 自动创建 data/ 目录（如不存在）
    - 使用 IF NOT EXISTS 确保幂等，重复执行不报错
    - 插入默认设置项
    """
    # 确保 data 目录存在
    os.makedirs(DB_DIR, exist_ok=True)

    # aiosqlite.connect() 返回一个异步上下文管理器
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row

        # 执行建表语句（每条语句以分号分隔）
        for statement in CREATE_TABLES_SQL.strip().split(";"):
            statement = statement.strip()
            if statement:
                await db.execute(statement)

        # ── 数据库迁移：为旧版本添加新字段 ──────────────
        migrations = [
            "ALTER TABLE analysis ADD COLUMN impact_level TEXT DEFAULT 'medium'",
            "ALTER TABLE analysis ADD COLUMN heat_score INTEGER DEFAULT 5",
            "ALTER TABLE analysis ADD COLUMN bullish_assets TEXT DEFAULT '[]'",
            "ALTER TABLE analysis ADD COLUMN bearish_assets TEXT DEFAULT '[]'",
        ]
        for migration in migrations:
            try:
                await db.execute(migration)
            except Exception:
                pass  # 字段已存在，忽略

        # 插入默认设置（仅当设置表为空时）
        cursor = await db.execute("SELECT COUNT(*) FROM settings")
        count = (await cursor.fetchone())[0]
        if count == 0:
            await db.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?)",
                ("push_enabled", "false"),
            )
            await db.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?)",
                ("push_time", "09:00"),
            )

        await db.commit()

    print(f"[完成] 数据库初始化完成: {DB_PATH}")
