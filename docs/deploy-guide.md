# 基金助手 — Render 免费部署指南

> 按照这个指南，大约 15 分钟就能把基金助手部署到云端，完全免费。

---

## 准备工作：你需要注册 3 个免费账号

| 服务 | 用途 | 注册链接 | 需要什么 |
|------|------|----------|----------|
| **GitHub** | 存放代码 | [github.com](https://github.com) | 邮箱 |
| **Render** | 运行后端 | [render.com](https://render.com) | GitHub 登录 |
| **cron-job.org** | 每天9点自动抓取 | [cron-job.org](https://cron-job.org) | 邮箱 |

> 全部免费，不需要信用卡。

---

## 第一步：把代码上传到 GitHub

1. 打开 [github.com](https://github.com)，登录你的账号
2. 点击右上角 **+** → **New repository**
3. 仓库名填写 `fund-assistant`，选择 **Private**（私密）
4. 点击 **Create repository**，不要勾选任何初始化选项
5. 创建后会看到一段命令，下面会用到

然后回到你的电脑，打开终端（Git Bash），依次执行：

```bash
# 进入项目目录
cd "D:/AI agent text/基金助手"

# 初始化 Git（如果还没做）
git init
git add .
git commit -m "v0.5.0: 准备云端部署"

# 关联你的 GitHub 仓库（把下面 YOUR_USERNAME 换成你的 GitHub 用户名）
git remote add origin https://github.com/YOUR_USERNAME/fund-assistant.git

# 推送到 GitHub
git branch -M main
git push -u origin main
```

---

## 第二步：在 Render 上部署

1. 打开 [render.com](https://render.com)，点 **Get Started** → 用 GitHub 账号登录
2. 进入 Dashboard，点 **New +** → **Web Service**
3. 在仓库列表中找到 `fund-assistant`，点 **Connect**
4. 填写配置：

   | 配置项 | 填写内容 |
   |--------|----------|
   | **Name** | `fund-assistant`（默认即可） |
   | **Region** | **Singapore**（新加坡，国内访问最快） |
   | **Branch** | `main` |
   | **Build Command** | `pip install -r requirements.txt` |
   | **Start Command** | `uvicorn backend.main:app --host 0.0.0.0 --port $PORT` |
   | **Plan** | **Free** |

5. 点 **Create Web Service**

6. 等待 2-3 分钟，看到 `Live` 绿色标签就说明部署成功了。

7. 记下你的 URL（类似 `https://fund-assistant-xxxx.onrender.com`），这就是你的基金助手云端地址！

### ⚠️ 设置 DeepSeek API Key（重要）

在 Render Dashboard → 你的服务 → **Environment** 标签 → 添加：

| Key | Value |
|-----|-------|
| `DEEPSEEK_API_KEY` | `你的DeepSeek API Key` |

> 你也可以换成自己的 DeepSeek API Key。

---

## 第三步：防止服务休眠

Render 免费版在 15 分钟无人访问后会休眠。需要用一个外部服务定期"敲门"。

1. 打开 [cron-job.org](https://cron-job.org)，注册账号
2. 点击 **Create Cronjob**
3. 填写：
   - **Title**：`保活 - 基金助手`
   - **URL**：`https://你的render域名/api/health`（例如 `https://fund-assistant-xxxx.onrender.com/api/health`）
   - **Execution schedule**：选择 `Every 5 minutes`
4. 点击 **Create**

> 这样 Render 就不会休眠了。cron-job.org 完全免费，每月可执行数万次请求。

---

## 第四步：设置每天 9 点自动抓取

在 cron-job.org 再创建一个定时任务：

1. 点击 **Create Cronjob**
2. 填写：
   - **Title**：`每日抓取 - 基金助手`
   - **URL**：`https://你的render域名/api/news/refresh`
   - **Execution schedule**：选择 `Custom` → 填写 `0 1 * * *`（UTC 时间凌晨 1 点 = 北京时间上午 9 点）
3. 点击 **Create**

> 每天北京时间 9:00，Render 会自动触发抓取资讯 + AI 分析。

---

## 第五步：验证

1. 用手机浏览器打开 `https://你的render域名`
2. 检查：
   - [ ] 页面能正常打开 ✅
   - [ ] 资讯列表有内容 ✅
   - [ ] 点击资讯能看到详情和 AI 分析 ✅
   - [ ] 可以搜索 ✅
   - [ ] 语言可以切换 ✅

---

## 完成！

你的基金助手现在 24 小时在线，不关电脑也能用。把网址添加到手机桌面就是一个完整的 App。

---

## 常见问题

### Q: Render 免费版够用吗？
A: 完全够。免费版提供 750 小时/月（刚好一个月），512MB 内存，对这个项目绰绰有余。

### Q: 数据会丢失吗？
A: Render 免费版的磁盘是临时的。如果服务重启（比如部署新版本），旧数据会丢失。但这个项目不存储用户数据，资讯和 AI 分析会自动重新抓取，不用担心。

### Q: 国内访问慢吗？
A: 选择新加坡节点后，国内访问延迟约 80-150ms（秒开级别），比美国节点快很多。

### Q: 如果想用 Docker 部署呢？
A: 把 `render.yaml` 中 `env: python` 改为 `env: docker`，并提供 `Dockerfile` 即可。
