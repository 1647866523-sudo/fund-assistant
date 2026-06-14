/**
 * 基金助手 — 应用入口
 * 路由管理 / 资讯列表 / 搜索 / 排序 / 过滤 / 详情 / 设置 / 语言切换
 */

// ── 状态 ────────────────────────────────────────────────
let currentRoute = "/";
let currentSort = "time";
let currentSearch = "";
let hideLowImpact = false;

// ── DOM 引用 ────────────────────────────────────────────
const $navTitle = document.getElementById("navTitle");
const $btnBack = document.getElementById("btnBack");
const $btnSettings = document.getElementById("btnSettings");
const $btnLang = document.getElementById("btnLang");
const $viewHome = document.getElementById("viewHome");
const $viewDetail = document.getElementById("viewDetail");
const $viewSettings = document.getElementById("viewSettings");
const $dateText = document.getElementById("dateText");
const $statusBar = document.getElementById("statusBar");
const $statusText = document.getElementById("statusText");
const $newsList = document.getElementById("newsList");
const $emptyState = document.getElementById("emptyState");
const $bottomNav = document.getElementById("bottomNav");
const $btnRefresh = document.getElementById("btnRefresh");
const $searchInput = document.getElementById("searchInput");
const $btnSearchClear = document.getElementById("btnSearchClear");
const $searchInfo = document.getElementById("searchInfo");
const $searchInfoText = document.getElementById("searchInfoText");
const $toggleLowImpact = document.getElementById("toggleLowImpact");
const $btnSearchInfoClear = document.getElementById("btnSearchInfoClear");

// ── 路由 ────────────────────────────────────────────────

function router() {
    const hash = window.location.hash.slice(1) || "/";
    currentRoute = hash;

    $viewHome.style.display = "none";
    $viewDetail.style.display = "none";
    $viewSettings.style.display = "none";

    if (hash === "/") {
        $viewHome.style.display = "block";
        $navTitle.textContent = t("appName");
        $btnBack.style.display = "none";
        $btnSettings.parentElement.style.display = "flex";
        updateBottomNav("/");
        loadNewsList();
    } else if (hash.startsWith("/detail/")) {
        const newsId = hash.split("/")[2];
        $viewDetail.style.display = "block";
        $navTitle.textContent = t("newsDetail");
        $btnBack.style.display = "block";
        $btnSettings.parentElement.style.display = "none";
        updateBottomNav(null);
        loadDetail(newsId);
    } else if (hash === "/settings") {
        $viewSettings.style.display = "block";
        $navTitle.textContent = t("settings");
        $btnBack.style.display = "block";
        $btnSettings.parentElement.style.display = "none";
        updateBottomNav("/settings");
        loadSettings();
    } else {
        window.location.hash = "#/";
    }
}

function updateBottomNav(activeRoute) {
    const items = $bottomNav.querySelectorAll(".nav-item");
    items.forEach((item) => {
        if (activeRoute && item.dataset.route === activeRoute) {
            item.classList.add("nav-item--active");
        } else {
            item.classList.remove("nav-item--active");
        }
    });
}

// ── 资讯列表 ────────────────────────────────────────────

async function loadNewsList() {
    showLoadingSkeleton();

    try {
        let data;
        if (currentSearch) {
            data = await fetchSearch(currentSearch, currentSort);
        } else {
            data = await fetchNews(null, currentSort);
        }

        let newsItems = data.news || [];
        // 低影响过滤
        if (hideLowImpact) {
            newsItems = newsItems.filter((n) => n.impact_level !== "low");
        }

        // 更新搜索提示
        if (currentSearch) {
            $searchInfo.style.display = "flex";
            $searchInfoText.textContent =
                t("searchResult") + `: "${currentSearch}" (${data.total} ${t("total") || "results"})`;
        } else {
            $searchInfo.style.display = "none";
        }

        if (newsItems.length > 0) {
            renderNewsCards(newsItems);
        } else if (currentSearch) {
            showEmptyState(t("searchEmpty"), "");
        } else {
            showEmptyState(t("noNews"), t("noNewsDesc"));
        }
    } catch (error) {
        showEmptyState(t("loadFailed"), error.message || t("confirmBackend"));
    }
}

function renderNewsCards(newsList) {
    $emptyState.style.display = "none";
    const oldCards = $newsList.querySelectorAll(".news-card");
    oldCards.forEach((card) => card.remove());

    newsList.forEach((item) => {
        const card = createNewsCard(item);
        $newsList.appendChild(card);
    });
}

function createNewsCard(news) {
    const card = document.createElement("div");
    card.className = "news-card";
    if (news.impact_level === "low") {
        card.classList.add("news-card--low");
    }
    card.addEventListener("click", () => {
        window.location.hash = `#/detail/${news.id}`;
    });

    // 标题：中文模式下优先显示 AI 分析的中文概括
    const title = document.createElement("div");
    title.className = "news-card__title";
    if (currentLang === "zh" && news.impact_title) {
        // 中文模式 + 有 AI 分析 → 显示中文概括作为主标题
        title.textContent = news.impact_title;
        // 原始标题作为副标题（小字）
        const subTitle = document.createElement("div");
        subTitle.className = "news-card__subtitle";
        subTitle.textContent = news.title;
        card.appendChild(title);
        card.appendChild(subTitle);
    } else {
        // 英文模式或无分析 → 显示原始标题
        title.textContent = news.title;
        card.appendChild(title);
    }

    // 标签行：只显示影响等级 + 影响概括
    const tags = document.createElement("div");
    tags.className = "news-card__tags";

    // 影响等级
    if (news.impact_level) {
        const levelTag = document.createElement("span");
        levelTag.className = `level-tag level-tag--${news.impact_level}`;
        levelTag.textContent = tImpactLevel(news.impact_level);
        tags.appendChild(levelTag);
    }

    // 影响概括（已包含利好/利空具体说明，如"利好黄金，利空美元"）
    if (news.impact_title) {
        const impactTag = document.createElement("span");
        impactTag.className = "news-card__impact";
        impactTag.textContent = news.impact_title;
        tags.appendChild(impactTag);
    }

    // 底部
    const meta = document.createElement("div");
    meta.className = "news-card__meta";

    const source = document.createElement("span");
    source.textContent = news.source_name || t("unknownSource");

    const rightMeta = document.createElement("span");
    rightMeta.style.display = "flex";
    rightMeta.style.alignItems = "center";
    rightMeta.style.gap = "6px";

    // 热度分
    if (news.heat_score) {
        const heatBadge = document.createElement("span");
        const h = news.heat_score;
        heatBadge.className = `heat-badge${h >= 7 ? " heat-badge--high" : ""}${h <= 3 ? " heat-badge--low" : ""}`;
        heatBadge.textContent = `🔥 ${h}`;
        rightMeta.appendChild(heatBadge);
    }

    const time = document.createElement("span");
    time.textContent = news.published_at ? formatBeijingTime(news.published_at) : "";
    rightMeta.appendChild(time);

    meta.appendChild(source);
    meta.appendChild(rightMeta);
    // title 已在语言判断逻辑中追加
    card.appendChild(tags);
    card.appendChild(meta);

    return card;
}

function showLoadingSkeleton() {
    $emptyState.style.display = "none";
    const oldCards = $newsList.querySelectorAll(".news-card");
    oldCards.forEach((card) => card.remove());

    for (let i = 0; i < 3; i++) {
        const skeleton = document.createElement("div");
        skeleton.className = "news-card skeleton-card";
        skeleton.innerHTML = `
            <div class="skeleton" style="height:18px;width:80%;margin-bottom:8px;"></div>
            <div class="skeleton" style="height:12px;width:50%;margin-bottom:8px;"></div>
            <div class="skeleton" style="height:12px;width:35%;"></div>
        `;
        $newsList.appendChild(skeleton);
    }
}

function showEmptyState(title, desc) {
    const oldCards = $newsList.querySelectorAll(".news-card, .skeleton-card");
    oldCards.forEach((card) => card.remove());
    $emptyState.style.display = "block";
    $emptyState.querySelector(".empty-title").textContent = title;
    $emptyState.querySelector(".empty-desc").textContent = desc;
}

// ── 资讯详情 ────────────────────────────────────────────

async function loadDetail(id) {
    const $detailContent = document.getElementById("detailContent");
    $detailContent.innerHTML = `<div class="empty-state"><p>${t("loadingDetail")}</p></div>`;

    try {
        const data = await fetchNewsDetail(parseInt(id));
        if (data.error) {
            $detailContent.innerHTML = `
                <div class="empty-state">
                    <div class="empty-icon">❌</div>
                    <p class="empty-title">${t("notFound")}</p>
                    <p class="empty-desc">${t("notFoundDesc")}</p>
                </div>`;
            return;
        }
        renderDetail(data);
    } catch (error) {
        $detailContent.innerHTML = `
            <div class="empty-state">
                <div class="empty-icon">❌</div>
                <p class="empty-title">${t("loadFailed")}</p>
                <p class="empty-desc">${error.message}</p>
            </div>`;
    }
}

function renderDetail(data) {
    const $detailContent = document.getElementById("detailContent");

    const analysis = data.analysis;
    const isZh = currentLang === "zh";

    // ═══ 第一层：概括标题 ═══
    let titleHtml;
    if (isZh && analysis && analysis.impact_title) {
        titleHtml = `
            <h2 class="detail-title">${escapeHtml(analysis.impact_title)}</h2>
            <p class="detail-title-original">${escapeHtml(data.title)}</p>`;
    } else {
        titleHtml = `<h2 class="detail-title">${escapeHtml(data.title)}</h2>`;
    }

    // ═══ 第二层：资讯内容 + 来源链接 ═══
    const sourceLabel = isZh ? "来源" : "Source";
    const timeLabel = isZh ? "北京时间" : "Beijing Time";
    const beijingTime = data.published_at ? formatBeijingTime(data.published_at) : "";
    const viewOriginalLabel = isZh ? "查看原文 →" : "View Original →";

    let contentHtml;
    if (isZh && analysis && analysis.impact_detail) {
        contentHtml = `<div class="detail-body-text">${escapeHtml(analysis.impact_detail)}</div>`;
    } else if (data.summary) {
        contentHtml = `<p class="detail-summary">${escapeHtml(data.summary)}</p>`;
    } else {
        contentHtml = "";
    }

    // ═══ 第三层：AI 板块分析 ═══
    let analysisHtml = "";
    if (analysis && (analysis.impact_title || analysis.impact_detail)) {
        // 利好板块
        let bullishHtml = "";
        const bullishAssets = parseJsonArray(analysis.bullish_assets);
        if (bullishAssets.length > 0) {
            bullishHtml = `
                <div class="impact-row impact-row--bullish">
                    <span class="impact-label impact-label--bullish">📈 ${isZh ? "利好" : "Bullish"}</span>
                    <span class="impact-list">${bullishAssets.map(a => `<span class="impact-asset">${escapeHtml(a)}</span>`).join(" ")}</span>
                </div>`;
        }

        // 利空板块
        let bearishHtml = "";
        const bearishAssets = parseJsonArray(analysis.bearish_assets);
        if (bearishAssets.length > 0) {
            bearishHtml = `
                <div class="impact-row impact-row--bearish">
                    <span class="impact-label impact-label--bearish">📉 ${isZh ? "利空" : "Bearish"}</span>
                    <span class="impact-list">${bearishAssets.map(a => `<span class="impact-asset">${escapeHtml(a)}</span>`).join(" ")}</span>
                </div>`;
        }

        // 等级 + 热度标签
        let levelTag = "", heatTag = "";
        if (analysis.impact_level) {
            levelTag = `<span class="level-tag level-tag--${analysis.impact_level}">${tImpactLevel(analysis.impact_level)}</span>`;
        }
        if (analysis.heat_score) {
            const h = analysis.heat_score;
            const cls = h >= 7 ? " heat-badge--high" : h <= 3 ? " heat-badge--low" : "";
            heatTag = `<span class="heat-badge${cls}">${t("heatScore")} ${h}/10</span>`;
        }

        // 详细分析（英文模式或中文模式下没有独立正文时显示）
        let detailHtml = "";
        if (!isZh || !analysis.impact_detail) {
            detailHtml = `
                <div class="analysis-section">
                    <div class="analysis-section__label">📝 ${isZh ? "分析详情" : "Detail"}</div>
                    <div class="analysis-section__content">${escapeHtml(analysis.impact_detail || "-")}</div>
                </div>`;
        }

        analysisHtml = `
            <div class="analysis-box">
                <div class="analysis-box__title">
                    🤖 ${isZh ? "AI 板块分析" : "AI Sector Analysis"}
                    <div class="analysis-box__tags">${levelTag} ${heatTag}</div>
                </div>
                ${bullishHtml}
                ${bearishHtml}
                ${(!bullishAssets.length && !bearishAssets.length) ? `
                    <div class="impact-row">
                        <span class="impact-label impact-label--neutral">➡️ ${isZh ? "中性" : "Neutral"}</span>
                    </div>` : ""}
                ${detailHtml}
            </div>`;
    } else {
        analysisHtml = `
            <div class="empty-state" style="padding:var(--space-lg) 0;">
                <div class="empty-icon">🤖</div>
                <p class="empty-desc">${t("notAnalyzed")}</p>
                <p style="font-size:var(--font-aux);color:var(--color-text-light);margin-bottom:var(--space-md);">
                    ${t("analyzeHint")}
                </p>
                <button class="btn btn--primary btn--analyze" data-news-id="${data.id}">
                    🤖 ${t("analyzeBtn")}
                </button>
            </div>`;
    }

    $detailContent.innerHTML = `
        ${titleHtml}
        <div class="detail-source">
            <span>${sourceLabel}：${escapeHtml(data.source_name || t("unknownSource"))}</span>
            ${beijingTime ? ` · ${timeLabel} ${beijingTime}` : ""}
        </div>
        ${data.source_url ? `
            <a href="${escapeHtml(data.source_url)}" target="_blank" rel="noopener" class="btn btn--source-link">
                🔗 ${viewOriginalLabel}
            </a>` : ""}
        ${contentHtml}
        ${analysisHtml}
    `;
}

/**
 * 安全解析 JSON 数组字符串
 */
function parseJsonArray(raw) {
    if (!raw) return [];
    if (Array.isArray(raw)) return raw;
    try { return JSON.parse(raw); } catch (e) { return []; }
}

// ── 设置页 ──────────────────────────────────────────────

async function loadSettings() {
    try {
        const [settings, health] = await Promise.all([fetchSettings(), fetchHealth()]);
        const $togglePush = document.getElementById("togglePush");
        const $inputTime = document.getElementById("inputPushTime");
        if ($togglePush) $togglePush.checked = settings.push_enabled;
        if ($inputTime) $inputTime.value = settings.push_time || "09:00";

        const $statNews = document.getElementById("statNewsTotal");
        const $statAnalyzed = document.getElementById("statAnalyzed");
        const $statNext = document.getElementById("statNextJob");
        if ($statNews) $statNews.textContent = health.news_total || 0;
        if ($statAnalyzed) $statAnalyzed.textContent = health.analyzed_total || 0;
        if ($statNext && health.next_scheduled_job) {
            const d = new Date(health.next_scheduled_job);
            $statNext.textContent = `${d.getMonth() + 1}/${d.getDate()} ${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
        }

        // 应用 i18n 到设置页
        applyI18nToSettings();
    } catch (error) {
        console.error("加载设置失败:", error);
    }
}

function applyI18nToSettings() {
    document.querySelectorAll("[data-i18n]").forEach((el) => {
        const key = el.dataset.i18n;
        el.textContent = t(key);
    });
}

// ── 健康检查 ────────────────────────────────────────────

async function checkHealth() {
    const $statusDot = $statusBar.querySelector(".status-dot");
    try {
        const result = await fetchHealth();
        if (result.status === "ok") {
            $statusDot.className = "status-dot status-dot--ok";
            const n = result.news_total || 0;
            $statusText.textContent = n > 0
                ? `${t("backendOk")} - ${n} news`
                : t("backendOk");
            setTimeout(() => {
                $statusBar.style.opacity = "0";
                $statusBar.style.transition = "opacity 0.5s";
                setTimeout(() => { $statusBar.style.display = "none"; }, 500);
            }, 2000);
        }
    } catch (error) {
        $statusDot.className = "status-dot status-dot--error";
        $statusText.textContent = t("backendFail");
    }
}

// ── 下拉刷新 ────────────────────────────────────────────

let pullStartY = 0;
let pulling = false;

function setupPullToRefresh() {
    const main = document.querySelector(".main-content");
    main.addEventListener("touchstart", (e) => {
        if (window.scrollY === 0 && currentRoute === "/") {
            pullStartY = e.touches[0].clientY;
            pulling = true;
        }
    }, { passive: true });
    main.addEventListener("touchmove", (e) => {
        if (!pulling) return;
        if (e.touches[0].clientY - pullStartY > 40) {
            $statusBar.style.display = "flex";
            $statusBar.style.opacity = "1";
            $statusText.textContent = t("pullRefresh");
        }
    }, { passive: true });
    main.addEventListener("touchend", async () => {
        if (!pulling || !$statusText.textContent.includes("Refresh") || !$statusText.textContent.includes("松开")) return;
        pulling = false;
        $statusText.textContent = t("refreshing");
        try {
            await triggerRefresh();
            $statusText.textContent = t("refreshOk");
            await loadNewsList();
        } catch (err) {
            $statusText.textContent = t("refreshFail");
        }
        setTimeout(() => {
            $statusBar.style.opacity = "0";
            setTimeout(() => { $statusBar.style.display = "none"; }, 500);
        }, 1500);
    });
}

// ── 事件绑定 ────────────────────────────────────────────

window.addEventListener("hashchange", router);
$btnBack.addEventListener("click", () => window.history.back());
$btnSettings.addEventListener("click", () => { window.location.hash = "#/settings"; });

// 刷新
$btnRefresh.addEventListener("click", async () => {
    $btnRefresh.textContent = t("refreshing");
    $btnRefresh.disabled = true;
    try {
        await triggerRefresh();
        $btnRefresh.textContent = t("refreshOk");
        await loadNewsList();
    } catch (error) {
        $btnRefresh.textContent = t("refreshFail");
    } finally {
        setTimeout(() => {
            $btnRefresh.textContent = t("manualRefresh");
            $btnRefresh.disabled = false;
        }, 2000);
    }
});

// 详情页 AI 分析按钮（事件委托）
document.addEventListener("click", async (e) => {
    const analyzeBtn = e.target.closest(".btn--analyze");
    if (!analyzeBtn) return;
    const newsId = analyzeBtn.dataset.newsId;
    analyzeBtn.textContent = t("analyzing");
    analyzeBtn.disabled = true;
    try {
        const result = await triggerSingleAnalyze(parseInt(newsId));
        if (result.success) {
            await loadDetail(newsId);
        } else {
            analyzeBtn.textContent = t("analyzeFail");
            analyzeBtn.disabled = false;
        }
    } catch (error) {
        analyzeBtn.textContent = t("analyzeFail");
        analyzeBtn.disabled = false;
    }
});

// 搜索（防抖 400ms）
$searchInput.addEventListener("input", debounce(() => {
    const q = $searchInput.value.trim();
    if (q === currentSearch) return;
    currentSearch = q;
    $btnSearchClear.style.display = q ? "block" : "none";
    loadNewsList();
}, 400));

// 清除搜索
$btnSearchClear.addEventListener("click", () => {
    $searchInput.value = "";
    currentSearch = "";
    $btnSearchClear.style.display = "none";
    loadNewsList();
});
$btnSearchInfoClear.addEventListener("click", () => {
    $searchInput.value = "";
    currentSearch = "";
    $btnSearchClear.style.display = "none";
    loadNewsList();
});

// 排序切换
document.querySelector(".sort-tabs").addEventListener("click", (e) => {
    const tab = e.target.closest(".sort-tab");
    if (!tab) return;
    const sort = tab.dataset.sort;
    if (sort === currentSort) return;
    currentSort = sort;
    document.querySelectorAll(".sort-tab").forEach((t) => t.classList.toggle("sort-tab--active", t.dataset.sort === sort));
    loadNewsList();
});

// 低影响隐藏切换
$toggleLowImpact.addEventListener("change", () => {
    hideLowImpact = $toggleLowImpact.checked;
    loadNewsList();
});

// 设置页：推送开关
document.addEventListener("change", async (e) => {
    if (e.target.id !== "togglePush") return;
    try {
        await updateSettings({ push_enabled: e.target.checked });
    } catch (err) { console.error(err); }
});

// 设置页：推送时间
const $inputPushTime = document.getElementById("inputPushTime");
if ($inputPushTime) {
    $inputPushTime.addEventListener("change", debounce(async (e) => {
        try { await updateSettings({ push_time: e.target.value }); } catch (err) { console.error(err); }
    }, 500));
}

// 语言切换
$btnLang.addEventListener("click", () => {
    toggleLang();
});

// ── 初始化 ──────────────────────────────────────────────

function init() {
    // 初始化语言按钮文字
    $btnLang.textContent = currentLang === "zh" ? "EN" : "中文";
    $searchInput.placeholder = t("search");
    $dateText.textContent = formatDate(new Date());
    applyI18nToSettings();
    checkHealth();
    setupPullToRefresh();
    router();
}

document.addEventListener("DOMContentLoaded", init);
