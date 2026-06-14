# 基金助手 — 技术规范

> 版本：v1.0 | 更新日期：2026-06-14

---

## 1. 技术选型

### 1.1 整体架构

```
┌─────────────────────────────────────────────┐
│                  用户手机                     │
│  ┌──────────────────────────────────────┐   │
│  │        PWA 前端（浏览器/桌面）         │   │
│  │   HTML5 + CSS3 + Vanilla JavaScript  │   │
│  └──────────────┬───────────────────────┘   │
└─────────────────┼────────────────────────────┘
                  │ HTTP/HTTPS
┌─────────────────┼────────────────────────────┐
│           后端服务器（云/本地）                 │
│  ┌──────────────┴───────────────────────┐   │
│  │       Python 3.11+ FastAPI           │   │
│  │                                      │   │
│  │  ┌──────────┐  ┌──────────────┐     │   │
│  │  │ 资讯采集  │  │  AI 分析模块  │     │   │
│  │  │ (APScheduler) │ (大模型API)  │     │   │
│  │  └────┬─────┘  └──────┬───────┘     │   │
│  │       │               │              │   │
│  │  ┌────┴───────────────┴───────┐     │   │
│  │  │        SQLite 数据库        │     │   │
│  │  └────────────────────────────┘     │   │
│  └─────────────────────────────────────┘   │
└─────────────────────────────────────────────┘
```

### 1.2 技术栈明细

| 层级 | 技术 | 选型理由 |
|------|------|----------|
| **前端框架** | 原生 HTML/CSS/JS（无框架） | 零依赖，最快出原型，新手可读懂 |
| **PWA 能力** | Service Worker + Web Manifest | 离线缓存、添加到桌面 |
| **后端框架** | Python FastAPI | 轻量、自带 API 文档、异步支持好 |
| **数据库** | SQLite | 零配置、单文件、够用 |
| **定时任务** | APScheduler | Python 生态成熟方案 |
| **AI 分析** | DeepSeek API / OpenAI API | 性价比优先 |
| **部署** | 本地测试 → 云服务器（后续） | 分阶段推进 |

---

## 2. 后端设计

### 2.1 API 接口

| 方法 | 路径 | 功能 |
|------|------|------|
| `GET` | `/api/news` | 获取今日资讯列表 |
| `GET` | `/api/news/{id}` | 获取单条资讯详情（含 AI 分析） |
| `GET` | `/api/news?date=YYYY-MM-DD` | 获取指定日期资讯 |
| `POST` | `/api/news/refresh` | 手动触发刷新 |
| `GET` | `/api/settings` | 获取设置 |
| `PUT` | `/api/settings` | 更新设置 |

### 2.2 数据库表结构

```sql
-- 资讯表
CREATE TABLE news (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,              -- 原始标题
    summary TEXT,                     -- 摘要
    source_name TEXT,                 -- 来源名称
    source_url TEXT,                  -- 来源链接
    published_at TIMESTAMP,           -- 发布时间
    fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(source_url)
);

-- AI 分析表
CREATE TABLE analysis (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    news_id INTEGER UNIQUE,
    impact_title TEXT,                -- 影响概括（一句话）
    impact_detail TEXT,               -- 详细分析
    affected_assets TEXT,             -- 受影响资产（JSON 数组）
    sentiment TEXT,                   -- 整体情绪: positive/negative/neutral
    analyzed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (news_id) REFERENCES news(id)
);

-- 设置表
CREATE TABLE settings (
    key TEXT PRIMARY KEY,
    value TEXT
);
```

### 2.3 定时任务

- **调度器**：APScheduler
- **执行时间**：每天 09:00（可配置）
- **执行流程**：抓取 RSS/API → 去重 → 存入数据库 → 调用 AI 分析 → 存入分析结果

---

## 3. 前端设计

### 3.1 技术方案

| 项目 | 选择 |
|------|------|
| 框架 | 原生 JS（无框架依赖） |
| CSS | 纯 CSS + CSS Variables（主题色） |
| PWA | manifest.json + Service Worker |
| 图标 | 内联 SVG（无需额外下载） |

### 3.2 页面路由（SPA 简易路由）

- `#/` — 首页（资讯列表）
- `#/detail/{id}` — 资讯详情
- `#/settings` — 设置页

### 3.3 文件结构

```
src/
├── index.html           # 入口页面
├── manifest.json        # PWA 配置
├── sw.js               # Service Worker
├── css/
│   └── style.css       # 全局样式
├── js/
│   ├── app.js          # 应用入口 + 路由
│   ├── api.js          # API 请求封装
│   ├── components.js   # UI 组件渲染
│   └── utils.js        # 工具函数
└── icons/
    └── icon-192.png    # PWA 图标
```

---

## 4. 免费数据源技术对接

### 4.1 NewsAPI.org
- 端点：`https://newsapi.org/v2/top-headlines`
- 参数：`category=business`, `language=en`
- 限额：100 次/天（免费）
- API Key：需注册获取

### 4.2 RSS 源（备用/补充）
- Yahoo Finance: `https://finance.yahoo.com/news/rssindex`
- MarketWatch: `https://feeds.content.dowjones.io/public/rss/mw_topstories`
- CNBC: `https://www.cnbc.com/id/100003114/device/rss/rss.html`
- Reuters: `https://www.reutersagency.com/feed/`

### 4.3 爬取策略
- 先尝试 NewsAPI，失败则降级到 RSS
- 每条 RSS 条目按 `link` 去重
- 单次抓取最多保留 30 条资讯

---

## 5. AI 分析模块

### 5.1 模型选择

| 选项 | 费用 | 推荐度 |
|------|------|--------|
| **DeepSeek-V3** | ~¥1/百万 token | ⭐⭐⭐ 性价比最高 |
| OpenAI GPT-4o-mini | ~¥0.5/百万 token（输入） | ⭐⭐ 质量好但贵 |
| 本地小模型 | 免费 | ⭐ 质量一般 |

**首选 DeepSeek API**，在国内访问快、便宜、中文能力强。

### 5.2 Prompt 设计模板

```
你是一位资深金融分析师。请分析以下财经新闻对市场的潜在影响：

【新闻标题】：{title}
【新闻摘要】：{summary}
【来源】：{source}

请按以下格式输出：
1. 影响概括（一句话，不超过30字）
2. 详细分析（2-3句话，说明原因和逻辑）
3. 受影响资产（列出2-4个可能受影响的资产类别）
4. 影响方向（利好/利空/中性）
```

### 5.3 费用估算

- 假设每天 20 条资讯，每条分析 500 token 输入 + 200 token 输出
- 每天消耗：20 × 700 = 14,000 token
- 每月消耗：14,000 × 30 = 420,000 token
- DeepSeek 费用：约 ¥0.4-0.8/月 ✅ 远在预算内

---

## 6. 部署方案

### 6.1 原型阶段（当前）
- 后端：本地运行（`python main.py`）
- 前端：本地 HTTP 服务器
- 测试：同一 WiFi 下手机浏览器访问

### 6.2 正式阶段（后续）
- 云服务器：阿里云 / 腾讯云轻量服务器（~¥50/月）
- 或免费方案：Railway / Render / Vercel（前端）+ PythonAnywhere（后端）
