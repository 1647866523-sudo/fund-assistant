/**
 * 基金助手 — 国际化 (i18n)
 * 支持中文(zh)和英文(en)切换，语言选择保存在 localStorage
 */

const STRINGS = {
    zh: {
        appName: "基金助手",
        loading: "加载中...",
        loadingDetail: "正在加载详情...",
        noNews: "暂无资讯",
        noNewsDesc: "资讯将在每日上午 9:00 自动更新",
        loadFailed: "加载失败",
        confirmBackend: "请确认后端已启动",
        backendOk: "后端已连接",
        backendFail: "后端未连接",
        manualRefresh: "手动刷新 →",
        refreshing: "刷新中...",
        refreshOk: "刷新完成",
        refreshFail: "刷新失败，请重试",
        today: "今天",
        source: "来源",
        unknownSource: "未知来源",
        search: "搜索资讯...",
        sortLatest: "最新",
        sortHot: "最热",
        hideLow: "隐藏低影响",
        showAll: "全部显示",
        heatScore: "热度",
        aiAnalysis: "AI 分析",
        analyzing: "AI 分析中...",
        analyzeBtn: "AI 分析这条资讯",
        analyzeFail: "分析失败，点击重试",
        notAnalyzed: "AI 分析尚未生成",
        analyzeHint: "点击下方按钮，AI 将自动分析此资讯对市场的影响",
        impactSummary: "影响概括",
        detailAnalysis: "详细分析",
        affectedAssets: "受影响资产",
        sentimentLabel: { positive: "利好", negative: "利空", neutral: "中性" },
        impactLevel: { high: "重大影响", medium: "中等影响", low: "轻微影响" },
        notFound: "资讯不存在",
        notFoundDesc: "该资讯可能已被删除",
        offline: "当前离线",
        offlineDesc: "请检查网络连接后重试",
        navHome: "首页",
        navSettings: "设置",
        settings: "设置",
        notifySettings: "通知设置",
        pushNotify: "推送通知",
        pushTime: "推送时间",
        dataStats: "数据统计",
        newsTotal: "资讯总数",
        analyzedCount: "已 AI 分析",
        nextJob: "下次定时任务",
        about: "关于",
        version: "版本",
        dataSource: "数据来源",
        aiModel: "AI 模型",
        langSwitch: "EN",
        newsDetail: "资讯详情",
        back: "← 返回",
        pullRefresh: "↓ 松开刷新...",
        searchResult: "搜索结果",
        searchEmpty: "未找到相关资讯",
    },
    en: {
        appName: "Fund Assistant",
        loading: "Loading...",
        loadingDetail: "Loading detail...",
        noNews: "No News",
        noNewsDesc: "News will update daily at 9:00 AM",
        loadFailed: "Load Failed",
        confirmBackend: "Please confirm the server is running",
        backendOk: "Backend Connected",
        backendFail: "Backend Offline",
        manualRefresh: "Refresh →",
        refreshing: "Refreshing...",
        refreshOk: "Refreshed",
        refreshFail: "Refresh failed, retry",
        today: "Today",
        source: "Source",
        unknownSource: "Unknown",
        search: "Search news...",
        sortLatest: "Latest",
        sortHot: "Hot",
        hideLow: "Hide Low-Impact",
        showAll: "Show All",
        heatScore: "Heat",
        aiAnalysis: "AI Analysis",
        analyzing: "Analyzing...",
        analyzeBtn: "Analyze this news",
        analyzeFail: "Analysis failed, tap to retry",
        notAnalyzed: "AI analysis not yet generated",
        analyzeHint: "Tap the button below to analyze this news with AI",
        impactSummary: "Impact Summary",
        detailAnalysis: "Detailed Analysis",
        affectedAssets: "Affected Assets",
        sentimentLabel: { positive: "Bullish", negative: "Bearish", neutral: "Neutral" },
        impactLevel: { high: "High Impact", medium: "Medium Impact", low: "Low Impact" },
        notFound: "News not found",
        notFoundDesc: "This news may have been deleted",
        offline: "Offline",
        offlineDesc: "Please check your network connection",
        navHome: "Home",
        navSettings: "Settings",
        settings: "Settings",
        notifySettings: "Notification",
        pushNotify: "Push Notification",
        pushTime: "Push Time",
        dataStats: "Statistics",
        newsTotal: "Total News",
        analyzedCount: "AI Analyzed",
        nextJob: "Next Scheduled",
        about: "About",
        version: "Version",
        dataSource: "Data Source",
        aiModel: "AI Model",
        langSwitch: "中文",
        newsDetail: "News Detail",
        back: "← Back",
        pullRefresh: "↓ Release to refresh...",
        searchResult: "Search Results",
        searchEmpty: "No matching news found",
    },
};

let currentLang = localStorage.getItem("lang") || "zh";

function t(key) {
    const langPack = STRINGS[currentLang] || STRINGS.zh;
    return langPack[key] || STRINGS.zh[key] || key;
}

function tSentiment(sentiment) {
    return (STRINGS[currentLang] || STRINGS.zh).sentimentLabel[sentiment] || sentiment;
}

function tImpactLevel(level) {
    return (STRINGS[currentLang] || STRINGS.zh).impactLevel[level] || level;
}

/**
 * 全局应用当前语言到所有 data-i18n 元素
 * 遍历 DOM 中所有带 data-i18n 属性的元素，更新其文本
 */
function applyI18n() {
    document.querySelectorAll("[data-i18n]").forEach((el) => {
        const key = el.dataset.i18n;
        el.textContent = t(key);
    });
}

/**
 * 切换语言（无刷新）
 * 切换语言后通知 app.js 重新渲染当前视图
 */
function toggleLang() {
    currentLang = currentLang === "zh" ? "en" : "zh";
    localStorage.setItem("lang", currentLang);

    // 更新语言按钮文字
    const $btnLang = document.getElementById("btnLang");
    if ($btnLang) {
        $btnLang.textContent = currentLang === "zh" ? "EN" : "中文";
    }

    // 更新所有静态 i18n 元素
    applyI18n();

    // 更新搜索框 placeholder
    const $searchInput = document.getElementById("searchInput");
    if ($searchInput) {
        $searchInput.placeholder = t("search");
    }

    // 触发自定义事件，通知 app.js 重新渲染视图
    window.dispatchEvent(new CustomEvent("langchange"));
}
