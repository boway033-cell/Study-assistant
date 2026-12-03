"""Editable 16:9 layouts for source-grounded presentations."""
from __future__ import annotations

from math import ceil
from unicodedata import east_asian_width

from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt

THEMES = {
    "editorial": {
        "paper": (247, 244, 235), "ink": (28, 45, 43), "muted": (82, 92, 85),
        "accent": (156, 76, 49), "tint": (239, 231, 216), "card": (255, 253, 248),
        "cover": (24, 50, 47), "light": (247, 239, 222), "cover_accent": (227, 168, 122),
    },
    "conference": {
        "paper": (242, 247, 250), "ink": (20, 39, 64), "muted": (63, 82, 104),
        "accent": (22, 96, 149), "tint": (223, 237, 247), "card": (255, 255, 255),
        "cover": (16, 32, 57), "light": (240, 247, 251), "cover_accent": (117, 195, 232),
    },
    "minimal": {
        "paper": (255, 255, 255), "ink": (34, 37, 42), "muted": (83, 86, 93),
        "accent": (80, 72, 138), "tint": (241, 239, 250), "card": (248, 247, 252),
        "cover": (243, 241, 250), "light": (35, 34, 42), "cover_accent": (80, 72, 138),
    },
}

ROLE_LABELS = {
    "evidence": "关键证据", "limitations": "局限与边界", "summary": "总结",
    "comparison": "观点与结果比较",
}


def _rect(slide, x, y, w, h, color):
    rect = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    rect.fill.solid()
    rect.fill.fore_color.rgb = RGBColor(*color)
    rect.line.fill.background()
    rect.shadow.inherit = False


def _text(slide, x, y, w, h, value, size, color, *, bold=False, floor=10, balance=False):
    value = str(value or "")
    if not value:
        return
    # Estimate a conservative size for mixed CJK and Latin before PowerPoint wraps.
    def line_width(text):
        return sum(1.05 if east_asian_width(char) in "WF" else .62 for char in text)

    def fits(text, points):
        lines = sum(max(1, ceil(line_width(line) * points / (w * 72 - 7))) for line in text.splitlines())
        return lines * points * 1.20 <= h * 72 - 2

    minimum = min(size, floor)
    size = next((points for points in range(size, minimum - 1, -1) if fits(value, points)), minimum)
    if not fits(value, size):
        visible = len(value)
        while visible > 1 and not fits(value[:visible].rstrip() + "…", size):
            visible -= 1
        value = value[:visible].rstrip() + "…"
    if balance and "\n" not in value and line_width(value) * size > w * 72:
        split_points = [index + 1 for index, char in enumerate(value)
                        if char in "，；。！？、,;.!? " and .30 * len(value) < index < .70 * len(value)]
        if split_points:
            point = min(split_points, key=lambda index: abs(index - len(value) / 2))
            first, second = value[:point].rstrip(), value[point:].lstrip()
            if max(line_width(first), line_width(second)) * size <= w * 72 - 7 and fits(first + "\n" + second, size):
                value = first + "\n" + second
    frame = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)).text_frame
    frame.word_wrap = True
    frame.vertical_anchor = MSO_ANCHOR.TOP
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = Pt(0)
    frame.text = value
    for paragraph in frame.paragraphs:
        paragraph.line_spacing = 1.12
        paragraph.space_after = Pt(0)
        font = paragraph.font
        font.name = "Microsoft YaHei"
        font.size = Pt(size)
        font.bold = bold
        font.color.rgb = RGBColor(*color)
        east_asian = OxmlElement("a:ea")
        east_asian.set("typeface", "Microsoft YaHei")
        paragraph._p.get_or_add_pPr().get_or_add_defRPr().append(east_asian)


def effective_layout(slide: dict, has_figure: bool) -> str:
    if has_figure:
        return "visual"
    layout = slide.get("layout")
    if layout in {"statement", "evidence", "comparison", "cards"}:
        return "cards" if layout == "comparison" and len(slide.get("bullets", [])) < 2 else layout
    return {"evidence": "evidence", "limitations": "evidence", "summary": "statement",
            "comparison": "comparison"}.get(slide.get("kind"), "cards")


def draw_slide(slide, spec: dict, index: int, count: int, theme: str, *, meta: str = "",
               refs: str = "", figure: dict | None = None) -> str:
    colors = THEMES.get(theme, THEMES["editorial"])
    bg = slide.background.fill
    bg.solid()
    bg.fore_color.rgb = RGBColor(*colors["cover" if index == 0 else "paper"])
    if index == 0:
        _rect(slide, 10.72, 0, 2.61, 7.5, colors["tint"])
        _rect(slide, 10.72, 0, .12, 7.5, colors["cover_accent"])
        _rect(slide, .93, 1.38, .8, .065, colors["cover_accent"])
        _text(slide, .94, .83, 9.0, .34, "文献汇报", 15, colors["cover_accent"], bold=True)
        _text(slide, .92, 1.77, 9.02, 2.43, spec["title"], 45, colors["light"], bold=True, floor=25, balance=True)
        _text(slide, .94, 4.43, 8.95, 1.23, spec.get("claim"), 23, colors["light"], floor=15)
        _text(slide, .94, 6.34, 9.03, .55, meta, 13, colors["light"])
        return "cover"

    layout = effective_layout(spec, bool(figure))
    role = ROLE_LABELS.get(spec.get("kind")) or ("对照" if layout == "comparison" else "文献研读")
    _text(slide, .79, .42, 10, .24, role, 12, colors["accent"], bold=True)
    _text(slide, .76, .78, 11.82, 1.07, spec["title"], 32, colors["ink"], bold=True, floor=22, balance=True)
    _rect(slide, .78, 1.94, 11.76, .023, colors["accent"])
    bullets = spec.get("bullets") or []
    claim = spec.get("claim") or ""

    if layout == "visual":
        from PIL import Image
        with Image.open(figure["path"]) as image:
            ratio = image.width / max(image.height, 1)
        width, height = min(5.31, 3.98 * ratio), min(3.98, 5.31 / ratio)
        _rect(slide, 6.85, 2.15, 5.69, 4.45, colors["card"])
        slide.shapes.add_picture(str(figure["path"]), Inches(9.695 - width / 2),
                                 Inches(4.23 - height / 2), width=Inches(width), height=Inches(height))
        _text(slide, 7.04, 6.33, 5.18, .22, f"原文第 {figure['page']} 页", 10, colors["muted"])
        _text(slide, .80, 2.17, 5.66, 1.69, claim, 24, colors["ink"], bold=True, floor=15)
        _bullet_rows(slide, bullets, .80, 3.98 if claim else 2.37, 5.66, 2.63 if claim else 4.08, colors)
    elif layout in {"comparison", "cards"} and bullets:
        _text(slide, .79, 2.15, 11.72, 1.24, claim, 25, colors["ink"], bold=True, floor=16, balance=True)
        _cards(slide, bullets, 3.49 if claim else 2.18, 6.60, colors, comparison=layout == "comparison")
    else:
        height = 1.82 if bullets else 3.75
        if claim:
            _rect(slide, .78, 2.17, 11.76, height, colors["tint"])
            _rect(slide, .78, 2.17, .055, height, colors["accent"])
            _text(slide, 1.06, 2.40, 11.17, height - .43, claim, 30 if layout == "statement" else 26,
                  colors["ink"], bold=True, floor=17)
        _bullet_rows(slide, bullets, 1.06, 4.18 if claim else 2.30, 11.15, 2.38 if claim else 4.04, colors)

    _rect(slide, .78, 6.78, 11.76, .015, colors["tint"])
    _text(slide, .79, 6.90, 10.78, .34, refs, 10, colors["muted"], floor=8)
    _text(slide, 11.88, 6.89, .66, .34, f"{index + 1:02d}/{count:02d}", 10, colors["muted"])
    return layout


def _cards(slide, bullets, start, bottom, colors, *, comparison):
    columns = min(2, len(bullets))
    rows = ceil(len(bullets) / columns)
    width = 11.76 if columns == 1 else 5.78
    height = min(2.15, (bottom - start - .14 * (rows - 1)) / rows)
    for index, bullet in enumerate(bullets):
        x = .78 + (index % columns) * (width + .20)
        y = start + (index // columns) * (height + .14)
        _rect(slide, x, y, width, height, colors["tint" if comparison and index % 2 == 0 else "card"])
        _rect(slide, x + .23, y + .29, .29, .035, colors["accent"])
        _text(slide, x + .23, y + .42, width - .46, height - .52, bullet, 19, colors["ink"], floor=13)


def _bullet_rows(slide, bullets, x, top, width, height, colors):
    spacing = height / max(1, len(bullets))
    for index, bullet in enumerate(bullets):
        y = top + index * spacing
        _rect(slide, x, y + .11, .10, .032, colors["accent"])
        _text(slide, x + .21, y, width - .24, spacing - .06, bullet, 17, colors["ink"], floor=11)
