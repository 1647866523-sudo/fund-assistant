"""
PWA 图标生成脚本
生成 192x192 和 512x512 的 PNG 图标
设计：淡蓝圆角方形 + 白色上升箭头（象征基金增长）
"""
import os
from PIL import Image, ImageDraw


def create_icon(size: int, output_path: str):
    """生成指定尺寸的 App 图标"""
    # 颜色（与设计规范一致）
    bg_color = (100, 181, 246)        # #64B5F6 主色
    bg_dark = (66, 165, 245)          # #42A5F5 深色（渐变底部）
    white = (255, 255, 255)

    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # ── 背景：圆角方形 ──────────────────────────────────
    margin = int(size * 0.08)   # 8% 边距
    radius = int(size * 0.18)   # 圆角半径

    # 用矩形+圆形模拟圆角矩形（Pillow 简单方法）
    draw.rounded_rectangle(
        [margin, margin, size - margin, size - margin],
        radius=radius,
        fill=bg_color,
    )

    # ── 图标：上升箭头 + 横线（象征基金增长） ──────────
    cx = size // 2
    cy = size // 2 - int(size * 0.05)
    arrow_size = int(size * 0.28)  # 箭头大小

    # 竖线
    line_width = max(int(size * 0.08), 4)
    draw.line(
        [(cx, cy + arrow_size), (cx, cy - arrow_size)],
        fill=white,
        width=line_width,
    )

    # 箭头尖端（向上的三角形）
    arrow_head = int(size * 0.12)
    arrow_points = [
        (cx, cy - arrow_size - arrow_head // 2),       # 顶点
        (cx - arrow_head, cy - arrow_size + arrow_head * 2 // 3),
        (cx + arrow_head, cy - arrow_size + arrow_head * 2 // 3),
    ]
    draw.polygon(arrow_points, fill=white)

    # ── 横线：箭头下方的基线 ──────────────────────────
    bar_width = int(size * 0.35)
    bar_y = cy + arrow_size + int(size * 0.06)
    bar_height = max(int(size * 0.04), 2)
    draw.rounded_rectangle(
        [
            cx - bar_width // 2,
            bar_y,
            cx + bar_width // 2,
            bar_y + bar_height,
        ],
        radius=bar_height // 2,
        fill=white,
    )

    # 保存
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    img.save(output_path, "PNG")
    print(f"  [OK] {os.path.basename(output_path)} ({size}x{size})")


if __name__ == "__main__":
    # 输出目录
    icons_dir = os.path.join(
        os.path.dirname(os.path.dirname(__file__)), "src", "icons"
    )
    os.makedirs(icons_dir, exist_ok=True)

    print("生成 PWA 图标...")
    create_icon(192, os.path.join(icons_dir, "icon-192.png"))
    create_icon(512, os.path.join(icons_dir, "icon-512.png"))
    print("图标生成完成！")
