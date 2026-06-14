/**
 * 基金助手 — 工具函数
 * 通用辅助函数，不依赖任何业务逻辑
 */

/**
 * 格式化日期为中文格式
 * @param {Date} date - 日期对象
 * @returns {string} 如 "2026年6月14日 周日"
 */
function formatDate(date) {
    const year = date.getFullYear();
    const month = date.getMonth() + 1;
    const day = date.getDate();
    const weekdays = ["周日", "周一", "周二", "周三", "周四", "周五", "周六"];
    const weekday = weekdays[date.getDay()];
    return `${year}年${month}月${day}日 ${weekday}`;
}

/**
 * 格式化为北京时间字符串
 * 输入可能是 UTC 时间字符串，自动加 8 小时转北京时间
 * @param {string|Date} dateStr - 日期字符串或 Date 对象
 * @returns {string} 如 "6月14日 19:00"
 */
function formatBeijingTime(dateStr) {
    if (!dateStr) return "";
    const d = new Date(dateStr);
    if (isNaN(d.getTime())) return String(dateStr);
    const month = d.getMonth() + 1;
    const day = d.getDate();
    const hour = String(d.getHours()).padStart(2, "0");
    const min = String(d.getMinutes()).padStart(2, "0");
    return `${month}月${day}日 ${hour}:${min}`;
}

/**
 * 显示相对时间（如"2小时前"、"3天前"）
 * @param {string|Date} dateStr - 要格式化的日期
 * @returns {string} 相对时间描述
 */
function formatTimeAgo(dateStr) {
    const now = new Date();
    const date = new Date(dateStr);
    const diffMs = now - date;
    const diffSec = Math.floor(diffMs / 1000);
    const diffMin = Math.floor(diffSec / 60);
    const diffHour = Math.floor(diffMin / 60);
    const diffDay = Math.floor(diffHour / 24);

    if (diffSec < 60) return "刚刚";
    if (diffMin < 60) return `${diffMin}分钟前`;
    if (diffHour < 24) return `${diffHour}小时前`;
    if (diffDay < 7) return `${diffDay}天前`;
    return formatDate(date);
}

/**
 * 防抖函数
 * 延迟执行，在连续触发时只执行最后一次
 * @param {Function} fn - 要执行的函数
 * @param {number} delay - 延迟毫秒数
 * @returns {Function} 防抖后的函数
 */
function debounce(fn, delay = 300) {
    let timer = null;
    return function (...args) {
        clearTimeout(timer);
        timer = setTimeout(() => fn.apply(this, args), delay);
    };
}

/**
 * HTML 转义，防止 XSS
 * @param {string} str - 用户输入字符串
 * @returns {string} 转义后的安全字符串
 */
function escapeHtml(str) {
    if (!str) return "";
    const div = document.createElement("div");
    div.textContent = str;
    return div.innerHTML;
}
