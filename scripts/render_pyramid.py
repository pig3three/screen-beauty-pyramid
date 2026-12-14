"""把手绘图合成为一张分行金字塔 PNG（夯在顶、NPC 在底）。

用法：
    python render_pyramid.py <data.json> [输出.png]
    python render_pyramid.py --vertical <data.json> [输出.png]   # 档位名称竖排文字

依赖 Pillow：pip install pillow
角色使用的图片优先级：handdrawn > still。两者都没有时画占位块。
输出默认写到 data.json 同目录的 pyramid.png。
"""

import base64
import io
import json
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

from PIL import Image, ImageDraw, ImageFont, ImageOps

W = 2400
MARGIN = 120
LABEL_W = 250
LABEL_GAP = 40
CONTENT_L = MARGIN + LABEL_W + LABEL_GAP
CONTENT_W = W - MARGIN - CONTENT_L
BG = (246, 241, 231)
INK = (43, 43, 43)
SUB = (110, 104, 96)
# 每档的头像边长和标签颜色
TIER_STYLE = {
    "夯": (520, (200, 55, 45)),
    "顶级": (440, (224, 138, 30)),
    "人上人": (380, (62, 142, 90)),
    "NPC": (320, (122, 122, 122)),
}
FONT_CANDIDATES = {
    True: [
        "C:/Windows/Fonts/msyhbd.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    ],
    False: [
        "C:/Windows/Fonts/msyh.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    ],
}
_fonts = {}


def font(size: int, bold: bool = False):
    key = (size, bold)
    if key not in _fonts:
        for path in FONT_CANDIDATES[bold]:
            if Path(path).exists():
                _fonts[key] = ImageFont.truetype(path, size)
                break
        else:
            _fonts[key] = ImageFont.load_default()
    return _fonts[key]


def load_image(base: Path, value: str):
    """支持相对路径、file:// 网址和 data: 图片（网页里粘贴进来）。"""
    if not value:
        return None
    if value.startswith("data:"):
        return Image.open(io.BytesIO(base64.b64decode(value.split(",", 1)[1])))
    if value.startswith("file://"):
        p = unquote(urlparse(value).path)
        if len(p) > 2 and p[0] == "/" and p[2] == ":":
            p = p[1:]
        path = Path(p)
    else:
        path = base / value
    return Image.open(path) if path.is_file() else None


def portrait(base: Path, value: str, side: int):
    """裁成正方形（人物偏上半身时优先保留脸部），加圆角。"""
    src = load_image(base, value)
    if src is None:
        return None
    img = ImageOps.exif_transpose(src).convert("RGB")
    w, h = img.size
    s = min(w, h)
    left = (w - s) // 2
    top = int((h - s) * 0.25)  # 竖图时偏上取，避免裁掉脸
    img = img.crop((left, top, left + s, top + s)).resize((side, side), Image.LANCZOS)
    mask = Image.new("L", (side, side), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, side - 1, side - 1), radius=int(side * 0.12), fill=255)
    out = Image.new("RGB", (side, side), BG)
    out.paste(img, (0, 0), mask)
    return out


def placeholder(side: int, role: str) -> Image.Image:
    img = Image.new("RGB", (side, side), (225, 218, 205))
    d = ImageDraw.Draw(img)
    d.text((side / 2, side / 2), role, fill=SUB, font=font(int(side * 0.1)), anchor="mm")
    return img


def wrap_lines(items: list, cell_w: int, gap: int, max_w: int) -> list:
    """按可用宽度把一档的人物拆成若干行。"""
    lines, cur = [], []
    per = max(1, (max_w + gap) // (cell_w + gap))
    for it in items:
        cur.append(it)
        if len(cur) == per:
            lines.append(cur)
            cur = []
    if cur:
        lines.append(cur)
    return lines


def layout(data: dict):
    """计算每一档的分行，返回 [(tier, side, color, lines)]。"""
    rows = []
    for tier, (side, color) in TIER_STYLE.items():
        items = [c for c in data["characters"] if c.get("tier") == tier]
        if items:
            rows.append((tier, side, color, wrap_lines(items, side, 40, CONTENT_W)))
    return rows


def main() -> None:
    vertical = "--vertical" in sys.argv
    args = [a for a in sys.argv[1:] if a != "--vertical"]
    if len(args) not in (1, 2):
        sys.exit(__doc__)
    data_path = Path(args[0]).resolve()
    base = data_path.parent
    out_path = Path(args[1]) if len(args) == 2 else base / ("pyramid-vertical.png" if vertical else "pyramid.png")
    data = json.loads(data_path.read_text(encoding="utf-8"))
    unknown = {c.get("tier") for c in data["characters"] if c.get("tier")} - set(TIER_STYLE)
    if unknown:
        sys.exit(f"data.json 中有未知档位：{unknown}，只允许 {list(TIER_STYLE)}")
    if not any(c.get("tier") for c in data["characters"]):
        sys.exit("data.json 中没有任何角色设置 tier，无法生成金字塔")

    rows = layout(data)

    # 先量高度再画图
    title_h, text_h, line_gap, row_gap = 200, 110, 50, 70
    height = MARGIN + title_h + sum(
        len(lines) * (side + text_h + line_gap) - line_gap + row_gap
        for _, side, _, lines in rows
    )
    canvas = Image.new("RGB", (W, height), BG)
    d = ImageDraw.Draw(canvas)

    title = f"《{data['title']}》女性角色颜值金字塔"
    title_x = CONTENT_L + CONTENT_W / 2
    d.text((title_x, MARGIN), title, fill=INK, font=font(84, True), anchor="ma")
    d.text((title_x, MARGIN + 110), f"{data['year']} · 从上到下：夯 → 顶级 → 人上人 → NPC", fill=SUB, font=font(44), anchor="ma")

    y = MARGIN + title_h
    for tier, side, color, lines in rows:
        # 档位名称排在左侧，和这一档的人物行对齐；--vertical 时文字逐字竖排
        band_h = len(lines) * (side + text_h + line_gap) - line_gap
        label_x = MARGIN + LABEL_W / 2
        if vertical:
            step = 70
            label_h = len(tier) * step + 40
            ly = y + (band_h - label_h) // 2
            badge_w = 120
            d.rounded_rectangle((label_x - badge_w / 2, ly, label_x + badge_w / 2, ly + label_h), radius=20, fill=color)
            for i, ch in enumerate(tier):
                d.text((label_x, ly + 20 + i * step), ch, fill=(255, 255, 255), font=font(56, True), anchor="ma")
            count_y = ly + label_h + 16
        else:
            label_h = 120
            ly = y + (band_h - label_h) // 2
            d.rounded_rectangle((MARGIN, ly, MARGIN + LABEL_W, ly + label_h), radius=20, fill=color)
            d.text((label_x, ly + label_h / 2), tier, fill=(255, 255, 255), font=font(60, True), anchor="mm")
            count_y = ly + label_h + 16
        d.text((label_x, count_y), f"{sum(len(l) for l in lines)} 人", fill=SUB, font=font(36), anchor="ma")

        role_f = font(max(36, int(side * 0.105)), True)
        actor_f = font(max(26, int(side * 0.078)))
        for line in lines:
            gap = 40
            total = len(line) * side + (len(line) - 1) * gap
            x = CONTENT_L + (CONTENT_W - total) // 2
            for c in line:
                img = portrait(base, c.get("handdrawn") or c.get("still") or "", side) or placeholder(side, c["role"])
                canvas.paste(img, (x, y))
                d.rounded_rectangle((x, y, x + side - 1, y + side - 1), radius=int(side * 0.12), outline=INK, width=4)
                d.text((x + side / 2, y + side + 12), c["role"], fill=INK, font=role_f, anchor="ma")
                d.text((x + side / 2, y + side + 12 + int(side * 0.13)), c["actor"], fill=SUB, font=actor_f, anchor="ma")
                x += side + gap
            y += side + text_h + line_gap
        y += row_gap - line_gap

    canvas.save(out_path)
    print(f"已生成 {out_path}（{W}x{canvas.size[1]}）")


if __name__ == "__main__":
    main()
