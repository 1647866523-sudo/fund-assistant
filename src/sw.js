/**
 * 基金助手 — Service Worker
 * PWA 离线缓存支持
 *
 * 缓存策略：
 * - 静态资源（CSS/JS/图标） → Cache First（缓存优先，提升加载速度）
 * - HTML 页面              → Network First（网络优先，保证内容最新）
 * - API 请求               → Network First（网络优先，失败返回缓存）
 */

const CACHE_VERSION = "v0.2.0";
const CACHE_NAME = `fund-assistant-${CACHE_VERSION}`;

// ── 预缓存资源列表 ────────────────────────────────────────
const PRECACHE_URLS = [
    "/",
    "/css/style.css",
    "/js/utils.js",
    "/js/api.js",
    "/js/app.js",
    "/icons/icon-192.png",
    "/icons/icon-512.png",
    "/manifest.json",
];

// ── 安装事件：预缓存核心资源 ─────────────────────────────
self.addEventListener("install", (event) => {
    console.log("[SW] 安装中...", CACHE_VERSION);

    self.skipWaiting();

    event.waitUntil(
        caches.open(CACHE_NAME).then((cache) => {
            console.log("[SW] 预缓存:", PRECACHE_URLS);
            // 逐个缓存，单个失败不影响整体
            return Promise.allSettled(
                PRECACHE_URLS.map((url) =>
                    cache.add(url).catch((err) => {
                        console.warn("[SW] 预缓存失败:", url, err);
                    })
                )
            );
        })
    );
});

// ── 激活事件：清理旧缓存 ─────────────────────────────────
self.addEventListener("activate", (event) => {
    console.log("[SW] 激活中...");

    event.waitUntil(
        caches.keys().then((cacheNames) => {
            return Promise.all(
                cacheNames
                    .filter((name) => name.startsWith("fund-assistant-") && name !== CACHE_NAME)
                    .map((name) => {
                        console.log("[SW] 清理旧缓存:", name);
                        return caches.delete(name);
                    })
            );
        }).then(() => self.clients.claim())
    );
});

// ── 请求拦截：分层缓存策略 ───────────────────────────────
self.addEventListener("fetch", (event) => {
    const { request } = event;
    const url = new URL(request.url);

    // 只处理 GET 请求
    if (request.method !== "GET") return;

    // 跳过非本域请求
    if (url.origin !== self.location.origin) return;

    // ── 策略 1：静态资源 → Cache First ──────────────────
    if (
        url.pathname.match(/\.(css|js|png|jpg|svg|ico|woff2?)$/) ||
        url.pathname === "/manifest.json"
    ) {
        event.respondWith(cacheFirst(request));
        return;
    }

    // ── 策略 2：API 请求 → Network First ──────────────────
    if (url.pathname.startsWith("/api/")) {
        event.respondWith(networkFirst(request));
        return;
    }

    // ── 策略 3：HTML 页面 → Network First ──────────────────
    event.respondWith(networkFirst(request));
});

// ══════════════════════════════════════════════════════════
// 缓存策略函数
// ══════════════════════════════════════════════════════════

/**
 * 缓存优先策略
 * 先从缓存读取，缓存未命中时走网络并更新缓存
 */
async function cacheFirst(request) {
    const cached = await caches.match(request);
    if (cached) return cached;

    try {
        const response = await fetch(request);
        if (response.ok) {
            const cache = await caches.open(CACHE_NAME);
            cache.put(request, response.clone());
        }
        return response;
    } catch (error) {
        // 网络失败且无缓存 → 返回错误
        return new Response("离线状态下该资源不可用", { status: 503 });
    }
}

/**
 * 网络优先策略
 * 先走网络，网络失败时回退到缓存
 */
async function networkFirst(request) {
    try {
        const response = await fetch(request);
        // 更新缓存
        if (response.ok) {
            const cache = await caches.open(CACHE_NAME);
            cache.put(request, response.clone());
        }
        return response;
    } catch (error) {
        // 网络失败，尝试返回缓存
        const cached = await caches.match(request);
        if (cached) return cached;

        // API 请求返回 JSON 错误
        if (request.url.includes("/api/")) {
            return new Response(
                JSON.stringify({ error: "offline", message: "当前离线，请检查网络连接" }),
                {
                    status: 503,
                    headers: { "Content-Type": "application/json" },
                }
            );
        }

        // 页面请求返回离线提示页
        return new Response(
            `<!DOCTYPE html><html lang="zh-CN"><head>
            <meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
            <title>基金助手 - 离线</title>
            <style>
              body { font-family: -apple-system, sans-serif; display:flex; align-items:center;
                     justify-content:center; min-height:100vh; background:#FAFAFA; color:#212121;
                     text-align:center; padding:24px; }
              .icon { font-size:64px; margin-bottom:16px; }
              h2 { margin-bottom:8px; }
              p { color:#616161; }
            </style></head><body>
            <div><div class="icon">📡</div><h2>当前离线</h2><p>请检查网络连接后重试</p></div>
            </body></html>`,
            { status: 503, headers: { "Content-Type": "text/html; charset=utf-8" } }
        );
    }
}

// ── 推送通知（预留）───────────────────────────────────────
self.addEventListener("push", (event) => {
    if (event.data) {
        const data = event.data.json();
        const title = data.title || "基金助手";
        const options = {
            body: data.body || "今日资讯已更新",
            icon: "/icons/icon-192.png",
            badge: "/icons/icon-192.png",
            data: { url: data.url || "/" },
        };
        event.waitUntil(self.registration.showNotification(title, options));
    }
});

self.addEventListener("notificationclick", (event) => {
    event.notification.close();
    event.waitUntil(
        clients.matchAll({ type: "window" }).then((clientList) => {
            for (const client of clientList) {
                if (client.url.includes(self.location.origin) && "focus" in client) {
                    return client.focus();
                }
            }
            return clients.openWindow(event.notification.data.url || "/");
        })
    );
});
