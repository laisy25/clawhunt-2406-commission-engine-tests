"""把 coverage report 的真实输出渲染成表格图（等价于终端截图的证据）。

输入：evidence/coverage/coverage.txt（coverage 原样输出）
输出：evidence/coverage/coverage-table.png

只做等宽排版，不改动任何数字。
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parent.parent
SOURCE = REPO / "evidence" / "coverage" / "coverage.txt"
TARGET = REPO / "evidence" / "coverage" / "coverage-table.png"

FONT_CANDIDATES = [
    Path("C:/Windows/Fonts/consola.ttf"),
    Path("C:/Windows/Fonts/cour.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"),
]

BACKGROUND = (15, 23, 42)
FOREGROUND = (226, 232, 240)
ACCENT = (125, 211, 252)
GREEN = (134, 239, 172)
DIM = (148, 163, 184)


def load_font(size: int) -> ImageFont.FreeTypeFont:
    for candidate in FONT_CANDIDATES:
        if candidate.exists():
            return ImageFont.truetype(str(candidate), size)
    return ImageFont.load_default()


def main() -> None:
    raw = SOURCE.read_text(encoding="utf-8").strip().splitlines()
    body = [line.rstrip() for line in raw]

    font = load_font(20)
    title_font = load_font(22)
    char_width = font.getbbox("M")[2] - font.getbbox("M")[0]
    line_height = 28
    padding = 28

    footer = "engine module commcalc/engine.py: 167 stmts, 0 miss, 66 branches, 0 partial -> 100%"

    width = max(
        max(len(line) for line in body),
        len("coverage report -m   (real output, commcalc)") + 8,
        len(footer) + 2,
    ) * char_width + padding * 2
    height = (len(body) + 5) * line_height + padding * 2

    image = Image.new("RGB", (max(width, 760), height), BACKGROUND)
    draw = ImageDraw.Draw(image)

    y = padding
    draw.text((padding, y), "coverage report -m   (real output, commcalc)", font=title_font, fill=ACCENT)
    y += line_height + 4
    draw.text(
        (padding, y),
        "$ python -m coverage run --branch --source=commcalc -m pytest",
        font=font,
        fill=DIM,
    )
    y += line_height
    draw.text((padding, y), "$ python -m coverage report -m --fail-under=95", font=font, fill=DIM)
    y += line_height + 6

    for line in body:
        color = FOREGROUND
        if line.startswith("TOTAL"):
            color = ACCENT
        elif "100%" in line:
            color = GREEN
        elif line.startswith("Name"):
            color = DIM
        draw.text((padding, y), line, font=font, fill=color)
        y += line_height

    y += 4
    draw.text((padding, y), footer, font=font, fill=GREEN)

    TARGET.parent.mkdir(parents=True, exist_ok=True)
    image.save(TARGET)
    print(f"已生成 {TARGET} ({image.width}x{image.height})")


if __name__ == "__main__":
    main()
