# CLAUDE.md — 基金助手项目指引

> 本文档为 Claude Code 提供项目上下文和工作指引。

---

## 项目简介

**基金助手** — 一款面向个人投资者的 PWA 移动端应用，每日定时收集全球股市重大资讯并通过 AI 分析事件影响。先做 PWA 原型，验证后升级为 React Native 跨平台 App。

---

## 标准文件路径指引

| 文档 | 路径 | 用途 |
|------|------|------|
| 📋 需求文档 | [`docs/requirements.md`](docs/requirements.md) | 功能需求、平台目标、非功能需求、数据源清单 |
| 🔧 技术规范 | [`docs/tech-spec.md`](docs/tech-spec.md) | 技术选型、架构图、API 设计、数据库表结构、部署方案 |
| 🎨 设计规范 | [`docs/design-spec.md`](docs/design-spec.md) | 色彩系统、字体、间距、组件设计、页面线框图、PWA 规范 |
| 📅 执行计划 | [`docs/execution-plan.md`](docs/execution-plan.md) | 5 阶段执行步骤、任务清单、验收标准、进度追踪 |
| 📝 开发日志 | [`dev-logs/`](dev-logs/) | 每日开发日志，记录完成事项、待办、问题、决策 |

---

## 工作说明

### 开发流程
1. **每阶段开始前**：阅读对应的执行计划章节，确认任务范围
2. **每步完成后**：更新 [`dev-logs/`](dev-logs/) 中当天的日志文件
3. **遇到决策点**：先参考需求文档和技术规范，不确定时与用户沟通
4. **阶段验收**：对照执行计划中的验收标准逐项确认

### 代码规范
- 后端 Python：遵循 PEP 8，函数命名 `snake_case`
- 前端 JS：ES6+，函数命名 `camelCase`，CSS 类名 `kebab-case`
- 注释：中文注释，解释"为什么"而非"是什么"
- 提交粒度：一个任务完成 = 一次提交

### 与用户沟通原则
- 用户是不懂代码的小白，**避免技术术语轰炸**
- 遇到技术选择时，用类比解释，给出明确推荐
- 每个阶段完成后，用**用户可见的效果**来汇报（截图/可访问的 URL）
- 不要一个阶段做太多事情，**小步快跑**

### 项目约束
- 数据源必须免费（标注来源）
- AI API 月度费用控制在 ¥50-100
- 原型阶段不需考虑上架应用商店
- 优先保证在 iPhone Safari 和 Android Chrome 上可用

---

## 项目目录结构

```
基金助手/
├── CLAUDE.md              ← 你在这里
├── docs/                  ← 项目文档
│   ├── requirements.md
│   ├── tech-spec.md
│   ├── design-spec.md
│   ├── execution-plan.md
│   └── deploy-guide.md    ← Render 免费部署指南
├── dev-logs/              ← 开发日志
│   └── log-2026-06-14.md
├── src/                   ← 前端代码（PWA）
│   ├── index.html         ← 入口 + PWA meta 标签 + SW 注册
│   ├── manifest.json      ← PWA 配置（含图标）
│   ├── sw.js              ← Service Worker（分层缓存+推送预留）
│   ├── css/
│   │   └── style.css
│   ├── js/
│   │   ├── app.js         ← 路由 + 列表 + 搜索 + 排序 + 过滤 + 详情 + 设置
│   │   ├── api.js         ← API 封装（health/news/search/analyze/settings）
│   │   ├── i18n.js        ← 中英文国际化语言包 + t()/toggleLang()
│   │   └── utils.js       ← 日期/防抖/HTML转义
│   └── icons/
│       ├── icon-192.png   ← PWA 图标 192x192
│       └── icon-512.png   ← PWA 图标 512x512
├── backend/               ← 后端代码（Python）
│   ├── main.py            ← FastAPI 入口 + 全部路由 + 定时任务
│   ├── database.py        ← SQLite 建表 + 初始化
│   ├── news_fetcher.py    ← RSS 多源抓取 + 去重 + 存取
│   ├── ai_analyzer.py     ← DeepSeek AI 分析 + 批量处理
│   ├── generate_icons.py  ← PWA 图标生成脚本
│   └── requirements.txt   ← Python 依赖
├── requirements.txt       ← Python 依赖（供 Render 自动检测）
├── render.yaml            ← Render 部署配置（Blueprint）
└── data/
    └── fund.db            ← SQLite 数据库（40条资讯 + 6条AI分析）
```

---

## 当前状态

- **阶段**：全部五个阶段 ✅ + v0.3 四项用户需求 ✅ + v0.4 中文资讯源 ✅
- **版本**：v0.5.0
- **下一步**：推送 GitHub → Render 云端部署
- **阻塞项**：无

### 最新更新 (v0.5.0)
1. **Bug 修复** — 版本号同步(v0.2→v0.5)、数据源描述更新、下拉刷新中文检测修复、重复脚本清理
2. **语言切换无刷新** — `toggleLang()` 不再 `location.reload()`，通过 `applyI18n()` + `langchange` 事件动态更新 UI
3. **全量 AI 分析** — 195/195 条资讯全部完成 AI 分析（143 条新增），0 失败
4. **Render 云端部署就绪** — 新增 `requirements.txt`、`render.yaml`、`docs/deploy-guide.md`

### 历史更新 (v0.4.0)
1. **中文资讯源** — 接入东方财富 7x24 快讯 JSON API（免费、无需注册）
2. **RSSHub 备用** — 财联社/金十/格隆汇/汇通网 × 3 实例容错
3. **数据库扩充** — 从 40 条扩至 195 条资讯，100 条来自中文源
4. **AI Prompt 适配** — 强制中文输出分析结果
5. **搜索验证** — 中文关键词搜索正常（"黄金"→5条）
