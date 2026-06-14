/**
 * API 请求封装
 * 所有与后端的通信集中在此模块
 */

// 后端 API 基础地址
// 开发环境：同域名下的 /api 路径（由 FastAPI 静态文件挂载提供）
// 也可配置为独立地址，如 http://localhost:8000
const API_BASE = "/api";

/**
 * 构建完整的 API URL
 * @param {string} path - API 路径，如 "/news"
 * @returns {string} 完整 URL
 */
function apiUrl(path) {
    return `${API_BASE}${path}`;
}

/**
 * 通用 fetch 封装，自动处理错误
 * @param {string} url - 请求 URL
 * @param {object} options - fetch 选项
 * @returns {Promise<object>} 解析后的 JSON 数据
 */
async function request(url, options = {}) {
    try {
        const response = await fetch(url, {
            headers: {
                "Content-Type": "application/json",
            },
            ...options,
        });

        if (!response.ok) {
            throw new Error(`HTTP ${response.status}: ${response.statusText}`);
        }

        return await response.json();
    } catch (error) {
        console.error(`[API] 请求失败: ${url}`, error);
        throw error;
    }
}

/**
 * 健康检查 — 检测后端是否正常运行
 * @returns {Promise<{status: string, version: string, timestamp: string}>}
 */
async function fetchHealth() {
    return request(apiUrl("/health"));
}

/**
 * 获取资讯列表
 * @param {string} [date] - 可选，日期 YYYY-MM-DD
 * @param {string} [sort="time"] - 排序方式："time" 或 "heat"
 * @returns {Promise<{date: string, news: Array, total: number}>}
 */
async function fetchNews(date, sort = "time") {
    const params = new URLSearchParams();
    if (date) params.set("date", date);
    if (sort) params.set("sort", sort);
    const qs = params.toString();
    return request(apiUrl(`/news${qs ? "?" + qs : ""}`));
}

/**
 * 搜索资讯
 * @param {string} query - 搜索关键词
 * @param {string} [sort="time"] - 排序方式
 * @returns {Promise<{query: string, news: Array, total: number}>}
 */
async function fetchSearch(query, sort = "time") {
    return request(apiUrl(`/news/search?q=${encodeURIComponent(query)}&sort=${sort}`));
}

/**
 * 获取单条资讯详情（含 AI 分析）
 * @param {number} id - 资讯 ID
 * @returns {Promise<object>}
 */
async function fetchNewsDetail(id) {
    return request(apiUrl(`/news/${id}`));
}

/**
 * 手动触发资讯刷新
 * @returns {Promise<object>}
 */
async function triggerRefresh() {
    return request(apiUrl("/news/refresh"), { method: "POST" });
}

/**
 * 获取 AI 分析进度统计
 * @returns {Promise<{news_total: number, analyzed: number, unanalyzed: number, progress_percent: number}>}
 */
async function fetchAnalyzeStatus() {
    return request(apiUrl("/analyze/status"));
}

/**
 * 批量触发 AI 分析
 * @param {number} [limit=20] - 分析数量上限
 * @returns {Promise<object>}
 */
async function triggerBatchAnalyze(limit = 20) {
    return request(apiUrl(`/analyze/batch?limit=${limit}`), { method: "POST" });
}

/**
 * 分析单条资讯
 * @param {number} newsId - 资讯 ID
 * @returns {Promise<object>}
 */
async function triggerSingleAnalyze(newsId) {
    return request(apiUrl(`/analyze/${newsId}`), { method: "POST" });
}

/**
 * 获取用户设置
 * @returns {Promise<object>}
 */
async function fetchSettings() {
    return request(apiUrl("/settings"));
}

/**
 * 更新用户设置
 * @param {object} data - 要更新的设置项，如 {push_enabled: true, push_time: "09:00"}
 * @returns {Promise<object>}
 */
async function updateSettings(data) {
    return request(apiUrl("/settings"), {
        method: "PUT",
        body: JSON.stringify(data),
    });
}
