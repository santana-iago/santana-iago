#!/usr/bin/env python3
from __future__ import annotations

import argparse
import base64
import html
import io
import re
from functools import cache
from hashlib import sha256
from pathlib import Path
from typing import Any

import cairosvg
import yaml
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
GENERATED = ROOT / "assets" / "generated"
# Widths refer to the artwork inside GitHub's profile column. At 320px the
# column is 238px wide. At 768px GitHub moves the user details to a sidebar.
PHONE_WIDTHS = {"small": 260, "mobile": 318, "tablet": 402}
MOBILE_WIDTH = PHONE_WIDTHS["mobile"]
BREAKPOINTS = {"desktop": 1280, "compact": 1024, "tablet": 460, "mobile": 374}
COMPACT_ROW_WIDTH = 564
STATUS_DESKTOP_WIDTH = 274
CARD_ICON_CENTER_X = 38
RASTER_EMBED_MAX_SIZE = 144
DOCS = ROOT / "docs"

THEMES = {
    "light": {
        "text": "#1f2328",
        "muted": "#57606a",
        "label": "#59636e",
        "line": "#d0d7de",
        "soft_line": "#eaeef2",
        "card": "#f6f8fa",
        "card_border": "#d0d7de",
        "icon_disc": "#ffffff",
        "arrow": "#656d76",
        "preview_bg": "#ffffff",
    },
    "dark": {
        "text": "#f0f6fc",
        "muted": "#9aa4b2",
        "label": "#98a2ae",
        "line": "#30363d",
        "soft_line": "#21262d",
        "card": "#161b22",
        "card_border": "#30363d",
        "icon_disc": "#161b22",
        "arrow": "#8b949e",
        "preview_bg": "#0d1117",
    },
}


def load_profile() -> dict[str, Any]:
    profile = yaml.safe_load((ROOT / "profile.yml").read_text(encoding="utf-8"))
    for section in ("status", "contacts", "featured", "current"):
        if not isinstance(profile.get(section), list) or not profile[section]:
            raise ValueError(f"Expected a non-empty list in {section}")
    return profile


def esc(value: str) -> str:
    return html.escape(str(value), quote=True)


@cache
def data_uri(relative: str, theme: str) -> str:
    path = ROOT / relative
    if theme == "dark":
        candidate = path.with_name(f"{path.stem}-dark{path.suffix}")
        if candidate.exists():
            path = candidate
    if path.suffix.lower() == ".svg":
        raw_text = path.read_text(encoding="utf-8")
        if "<image" not in raw_text:
            # Real vector artwork (not one of the brand marks, which are already a
            # raster wrapped in an <image>): rasterize it so it's embedded the same
            # proven way as everything else. A real vector SVG nested two levels
            # deep (data-uri SVG inside a data-uri SVG inside an <img>) with its own
            # prefers-color-scheme rule isn't reliably themed by real browsers —
            # confirmed live: the email/GitHub icons vanished in light mode despite
            # rendering correctly wherever this project uses a plain raster nested
            # image instead.
            png_bytes = cairosvg.svg2png(bytestring=raw_text.encode("utf-8"), output_width=144)
            return f"data:image/png;base64,{base64.b64encode(png_bytes).decode('ascii')}"
    raw = path.read_bytes()
    if path.suffix.lower() == ".png":
        with Image.open(io.BytesIO(raw)) as source:
            if max(source.size) > RASTER_EMBED_MAX_SIZE:
                # Project marks render at roughly 44px. Keep about 3x that
                # resolution for dense displays without embedding the full source.
                artwork = source.convert("RGBA")
                artwork.thumbnail((RASTER_EMBED_MAX_SIZE, RASTER_EMBED_MAX_SIZE), Image.Resampling.LANCZOS)
                with io.BytesIO() as compact:
                    artwork.save(compact, format="PNG", optimize=True)
                    raw = compact.getvalue()
    mime = {
        ".svg": "image/svg+xml",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
    }.get(path.suffix.lower())
    if not mime:
        raise ValueError(f"Unsupported asset type: {path}")
    return f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}"


def _theme_rules(c: dict[str, str]) -> str:
    return f"""
.surface{{fill:{c['preview_bg']}}}
.card-bg{{fill:{c['card']}}}
.card-border{{stroke:{c['card_border']}}}
.line{{stroke:{c['line']}}}
.soft-line{{stroke:{c['soft_line']}}}
.icon-disc{{fill:{c['icon_disc']};stroke:{c['card_border']}}}
.arrow{{stroke:{c['arrow']};fill:{c['arrow']}}}
.hero-headline{{font:italic 600 34px Georgia,'Times New Roman',serif;fill:{c['text']}}}
.hero-headline-mobile{{font:italic 600 21px Georgia,'Times New Roman',serif;letter-spacing:-.1px;fill:{c['text']}}}
.hero-copy{{font:400 13px ui-monospace,SFMono-Regular,Menlo,Monaco,Consolas,monospace;fill:{c['muted']}}}
.hero-copy-mobile{{font:400 13px ui-monospace,SFMono-Regular,Menlo,Monaco,Consolas,monospace;letter-spacing:-.08px;fill:{c['muted']}}}
.status-label{{font:600 10px ui-monospace,SFMono-Regular,Menlo,monospace;letter-spacing:1.4px;fill:{c['label']}}}
.status-value{{font:500 13px ui-monospace,SFMono-Regular,Menlo,monospace;fill:{c['text']}}}
.status-value-mobile{{font:500 13.5px ui-monospace,SFMono-Regular,Menlo,monospace;fill:{c['text']}}}
.contact-label{{font:600 10px ui-monospace,SFMono-Regular,Menlo,monospace;letter-spacing:1.45px;fill:{c['label']}}}
.contact-value{{font:600 13px ui-monospace,SFMono-Regular,Menlo,monospace;fill:{c['text']}}}
.contact-value-mobile{{font:600 13.5px ui-monospace,SFMono-Regular,Menlo,monospace;fill:{c['text']}}}
.ui{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif;fill:{c['text']}}}
.section{{font-size:15px;font-weight:500;letter-spacing:-.1px}}
.section-mobile{{font-size:18px;font-weight:600;letter-spacing:-.2px}}
.title{{font-size:14px;font-weight:700;letter-spacing:-.1px}}
.title-mobile{{font-size:17px;font-weight:700;letter-spacing:-.12px}}
.current-title{{font-size:14px;font-weight:700;letter-spacing:-.1px}}
.category{{font:700 10px ui-monospace,SFMono-Regular,Menlo,Monaco,Consolas,monospace;letter-spacing:.85px;fill:{c['label']}}}
.category-mobile{{font:700 11px ui-monospace,SFMono-Regular,Menlo,Monaco,Consolas,monospace;letter-spacing:.8px;fill:{c['label']}}}
.description{{font-size:12.5px;font-weight:400;fill:{c['muted']}}}
.description-mobile{{font-size:14.5px;font-weight:400;fill:{c['muted']}}}
.cert-title{{font-size:15px;font-weight:700;letter-spacing:-.12px}}
.cert-title-mobile{{font-size:15.5px;font-weight:700;letter-spacing:-.12px}}
.cert-subtitle{{font-size:10.5px;font-weight:400;fill:{c['muted']}}}
.cert-subtitle-mobile{{font-size:11px;font-weight:400;fill:{c['muted']}}}
.cert-status{{font:700 7.4px ui-monospace,SFMono-Regular,Menlo,Monaco,Consolas,monospace;letter-spacing:1.4px;fill:{c['label']}}}
"""


def svg_open(width: int, height: int, theme: str, *, surface: bool = True) -> list[str]:
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        f"<style>{_theme_rules(THEMES[theme])}</style>",
    ]
    if surface:
        parts.append(f'<rect class="surface" width="{width}" height="{height}"/>')
    return parts


def svg_close(parts: list[str]) -> str:
    # Only send rules used by this image, without duplicating a full stylesheet.
    classes = {name for group in re.findall(r'class="([^"]+)"', "".join(parts)) for name in group.split()}
    rules = [rule for rule in parts[1].splitlines() if rule.startswith(".") and rule[1:].split("{")[0] in classes]
    parts[1] = "<style>" + "".join(rules) + "</style>"
    return "".join(parts) + "</svg>"


def add_text(parts: list[str], x: float, y: float, value: str, cls: str, anchor: str | None = None) -> None:
    anchor_attr = f' text-anchor="{anchor}"' if anchor else ""
    parts.append(f'<text x="{x}" y="{y}" class="{cls}"{anchor_attr}>{esc(value)}</text>')


def add_multiline(parts: list[str], x: float, y: float, lines: list[str], cls: str, line_height: float) -> None:
    parts.append(f'<text x="{x}" y="{y}" class="{cls}">')
    for i, line in enumerate(lines):
        parts.append(f'<tspan x="{x}" dy="{0 if i == 0 else line_height}">{esc(line)}</tspan>')
    parts.append("</text>")


def add_image(parts: list[str], x: float, y: float, width: float, height: float, relative: str, theme: str) -> None:
    attrs = f'x="{x}" y="{y}" width="{width}" height="{height}" preserveAspectRatio="xMidYMid meet"'
    parts.append(f'<image href="{data_uri(relative, theme)}" {attrs}/>')


def add_project_logo(
    parts: list[str], item: dict[str, Any], theme: str, *, mobile: bool = False, x: float = 0, y: float = 0
) -> None:
    """Center each mark beside the heading, regardless of the artwork's aspect ratio."""
    width, height = item["logo_width"], item["logo_height"]
    if mobile:
        width = item.get("logo_width_mobile", min(width, 48))
        height = item.get("logo_height_mobile", min(height, 44))
    center_y = 32 if mobile else 38
    left, top = x + CARD_ICON_CENTER_X - width / 2, y + center_y - height / 2
    background = item.get(f"logo_background_{theme}", item.get("logo_background"))
    if background:
        parts.append(f'<rect x="{left}" y="{top}" width="{width}" height="{height}" '
                     f'rx="{min(width, height)/6:.2f}" fill="{esc(background)}"/>')
    padding = item.get("logo_padding", 0)
    add_image(parts, left + padding, top + padding, width - 2 * padding, height - 2 * padding,
              item["logo"], theme)


def add_line(parts: list[str], x1: float, y1: float, x2: float, y2: float, soft: bool = False) -> None:
    parts.append(f'<line class="{"soft-line" if soft else "line"}" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}"/>')


def add_arrow(parts: list[str], x: float, y: float) -> None:
    parts.append(
        f'<path d="M{x-4} {y+4} L{x+4} {y-4} M{x-1} {y-4} H{x+4} V{y+1}" '
        'fill="none" class="arrow" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/>'
    )


def wrap_words(value: str, max_chars: int, max_lines: int | None = None) -> list[str]:
    words = value.split()
    lines: list[str] = []
    current: list[str] = []
    for word in words:
        candidate = " ".join(current + [word])
        if current and len(candidate) > max_chars:
            lines.append(" ".join(current))
            current = [word]
        else:
            current.append(word)
    if current:
        lines.append(" ".join(current))
    if max_lines is not None and len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip(" .") + "…"
    return lines or [""]


def wrap_description(value: str, limit: int) -> list[str]:
    """Avoid a single stranded word when the preceding line can spare one."""
    lines = wrap_words(value, limit)
    if len(lines) > 1 and " " not in lines[-1]:
        head, _, word = lines[-2].rpartition(" ")
        tail = f"{word} {lines[-1]}"
        if head and len(tail) <= limit:
            lines[-2:] = [head, tail]
    return lines


def section_header(parts: list[str], title: str, width: int, mobile: bool) -> None:
    left = (10 if width < 300 else 16) if mobile else 2
    right = width - left
    add_text(parts, left, 27 if mobile else 22, title, "ui section-mobile" if mobile else "ui section")
    add_line(parts, left, 43 if mobile else 35, right, 43 if mobile else 35)


def generate_hero(profile: dict[str, Any], mobile: bool, theme: str, *, compact: bool = False,
                  width: int = MOBILE_WIDTH) -> str:
    meta = profile["meta"]
    if mobile:
        inset = 10 if width < 300 else 16
        headline_lines = wrap_words(meta["headline"], 22 if width < 300 else 25)
        copy_lines = wrap_words(meta["introduction"], (width - 2 * inset) // 8)
        copy_y = 32 + 25 * (len(headline_lines) - 1) + 23
        bottom_y = copy_y + 18 * (len(copy_lines) - 1) + 16
        parts = svg_open(width, bottom_y + 5, theme)
        add_line(parts, inset, 4, width - inset, 4)
        add_multiline(parts, inset, 32, headline_lines, "hero-headline-mobile", 25)
        add_multiline(parts, inset, copy_y, copy_lines, "hero-copy-mobile", 18)
        add_line(parts, inset, bottom_y, width - inset, bottom_y)
        return svg_close(parts)
    width = COMPACT_ROW_WIDTH if compact else 880
    headline_lines = wrap_words(meta["headline"], 50)
    copy_lines = wrap_words(meta["introduction"], 69 if compact else 90)
    headline_y = 42 if compact else 58
    copy_y = headline_y + 34 * (len(headline_lines) - 1) + (24 if compact else 34)
    bottom_y = copy_y + 18 * (len(copy_lines) - 1) + 22
    parts = svg_open(width, bottom_y + 9, theme)
    if compact:
        parts.append('<style>.hero-headline{font-size:22px}</style>')
    add_line(parts, 2, 8, width - 2, 8)
    add_multiline(parts, 5, headline_y, headline_lines, "hero-headline", 34)
    add_multiline(parts, 4, copy_y, copy_lines, "hero-copy", 18)
    add_line(parts, 2, bottom_y, width - 2, bottom_y)
    return svg_close(parts)


def generate_status_card(item: dict[str, Any], index: int, layout: str, theme: str) -> str:
    """Keep each status independently linkable in the rendered README."""
    compact = layout == "compact"
    mobile = layout in PHONE_WIDTHS
    width = PHONE_WIDTHS.get(layout, STATUS_DESKTOP_WIDTH)
    if compact:
        width = item["compact_width"]
    height = 56 if mobile else 72
    parts = svg_open(width, height, theme)
    if mobile:
        left = 10 if width < 300 else 16
        add_text(parts, left, 17, item["label"], "status-label")
        add_text(parts, left, 39, item["value"], "status-value-mobile")
        add_line(parts, left, height - 1, width - left, height - 1)
    else:
        if compact:
            parts.append('<style>.status-value{font-size:12px}</style>')
        left = 8 if compact else 14
        add_line(parts, 0, .5, width, .5)
        if index:
            add_line(parts, .5, 16, .5, height - 16)
        add_text(parts, left, 28, item["label"], "status-label")
        add_text(parts, left, 49, item["value"], "status-value")
        add_line(parts, 0, height - .5, width, height - .5)
    if item.get("url"):
        add_arrow(parts, width - 22, 14 if mobile else 22)
    return svg_close(parts)


def generate_contact_card(item: dict[str, Any], mobile: bool, theme: str, *, width: int = MOBILE_WIDTH) -> str:
    width, height = (width, 64) if mobile else (265, 76)
    parts = svg_open(width, height, theme, surface=False)
    parts.append(f'<rect class="card-bg card-border" x=".5" y=".5" width="{width-1}" height="{height-1}" rx="10"/>')
    cx, cy = (26 if width < 265 else CARD_ICON_CENTER_X), height / 2
    label = item["label"].upper()
    if label == "LINKEDIN":
        parts.append(f'<rect x="{cx-14}" y="{cy-14}" width="28" height="28" rx="7" fill="#0A66C2"/>')
        parts.append(f'<text x="{cx}" y="{cy+6}" text-anchor="middle" font-family="Arial" font-size="16" font-weight="700" fill="#ffffff">in</text>')
    else:
        parts.append(f'<rect class="icon-disc" x="{cx-14}" y="{cy-14}" width="28" height="28" rx="7"/>')
        add_image(parts, cx-8, cy-8, 16, 16, item["icon"], theme)
    text_x = cx + 26
    add_text(parts, text_x, cy-9, label, "contact-label")
    value_cls = "contact-value-mobile" if mobile and width >= 265 else "contact-value"
    value_lines = wrap_words(item["value"], max_chars=30 if mobile else 22, max_lines=2)
    if len(value_lines) == 1:
        add_text(parts, text_x, cy+14, value_lines[0], value_cls)
    else:
        add_multiline(parts, text_x, cy+8, value_lines, value_cls, 14)
    add_arrow(parts, width-20, cy-10)
    return svg_close(parts)


def mobile_project_row(item: dict[str, Any], theme: str, width: int = MOBILE_WIDTH) -> tuple[int, list[str]]:
    small = width < 300
    parts: list[str] = []
    left = 10 if small else 16
    title_x = 68 if small else 76
    title_limit = 17 if small else 25 if width == MOBILE_WIDTH else 30
    titles = item.get("title_lines") or [item["title"]]
    title_lines = [line for title in titles for line in wrap_words(title, title_limit)]
    category_lines = wrap_words(item["category"], (width - 2 * left) // 8)
    description_lines = wrap_description(item["description"], (width - 2 * left) // 8)
    title_y = 37 if len(title_lines) == 1 else 28
    category_y = max(69, title_y + 20 * (len(title_lines) - 1) + 21)
    description_y = category_y + 14 * (len(category_lines) - 1) + 23
    bottom = description_y + 20 * (len(description_lines) - 1) + 18
    if small:
        parts.append('<style>.title-mobile{font-size:15.5px}</style>')
    add_project_logo(parts, item, theme, mobile=True, x=-6 if small else 0)
    add_multiline(parts, title_x, title_y, title_lines, "ui title-mobile", 20)
    add_multiline(parts, left, category_y, category_lines, "category-mobile", 14)
    add_multiline(parts, left, description_y, description_lines, "ui description-mobile", 20)
    if item.get("url"):
        add_arrow(parts, width - 16, 20)
    add_line(parts, left, bottom, width - left, bottom)
    return bottom + 6, parts


def project_row(items: list[dict[str, Any]], layout: str, theme: str, *, featured: bool) -> list[str]:
    """Compute the baselines once per row. Every card has an independent destination."""
    if layout in PHONE_WIDTHS:
        width = PHONE_WIDTHS[layout]
        cards = []
        for item in items:
            height, row = mobile_project_row(item, theme, width)
            cards.append(svg_close(svg_open(width, height, theme) + row))
        return cards

    compact = layout == "compact"
    if compact:
        width = COMPACT_ROW_WIDTH // (3 if featured else 2)
        title_x, title_y = (12, 78) if featured else (80, 26)
        title_limit, category_limit, body_limit = (21, 27, 23) if featured else (22, 34, 36)
        category_x = body_x = 12
    elif featured:
        width = STATUS_DESKTOP_WIDTH
        title_x, title_y = 72, 20
        title_limit, category_limit, body_limit = 25, 28, 36
        category_x, body_x = 72, 8
    else:
        width = 390
        title_x, title_y = 84, 31
        title_limit, category_limit, body_limit = 36, 38, 38
        category_x = body_x = title_x

    titles, categories, descriptions = [], [], []
    for item in items:
        lines = item.get("title_lines" if featured else "title_lines_desktop")
        if compact and not featured:
            lines = None
        titles.append(lines or wrap_words(item["title"], title_limit))
        label = item["category"]
        if len(label) > category_limit and " · " in label:
            label_lines = label.split(" · ", 1)
            categories.append([label_lines[0] + " ·", label_lines[1]])
        else:
            categories.append(wrap_words(label, category_limit))
        descriptions.append(wrap_description(item["description"], body_limit))
    title_count = max(map(len, titles))
    if not featured and not compact and title_count > 1:
        title_y -= 8
    category_y = title_y + 18 * (title_count - 1) + 23
    if compact and not featured:
        category_y = max(70, category_y)
    desc_y = category_y + 14 * (max(map(len, categories)) - 1) + (28 if featured else 23)
    bottom = desc_y + 17 * (max(map(len, descriptions)) - 1) + 16
    if featured and not compact:
        bottom = max(bottom, 163)
    height = bottom + (1 if featured else 9)
    cards = []
    for index, item in enumerate(items):
        parts = svg_open(width, height, theme)
        if compact and featured:
            parts.append('<style>.category{font-size:9px;letter-spacing:.5px}</style>')
        add_project_logo(parts, item, theme, y=-5 if compact else 0)
        baseline = title_y + 9 * (title_count - len(titles[index]))
        add_multiline(parts, title_x, baseline, titles[index], "ui title" if featured else "ui current-title", 18)
        add_multiline(parts, category_x, category_y, categories[index], "category", 14)
        add_multiline(parts, body_x, desc_y, descriptions[index], "ui description", 17)
        if item.get("url"):
            add_arrow(parts, width - 18, 18)
        add_line(parts, 0, bottom, width, bottom)
        if index + 1 < len(items):
            add_line(parts, width - 1, 0, width - 1, bottom, True)
        cards.append(svg_close(parts))
    return cards


def generate_cert_card(item: dict[str, Any], mobile: bool, theme: str) -> str:
    if mobile:
        width, height = MOBILE_WIDTH, 92
        parts = svg_open(width, height, theme)
        parts.append(f'<rect class="card-bg card-border" x=".5" y="4.5" width="{width - 1}" height="83" rx="10"/>')
        add_image(parts, 16, 31, item["logo_width"] + 8, item["logo_height"] + 3, item["logo"], theme)
        text_x = 137
        add_text(parts, text_x, 31, item["title"], "ui cert-title-mobile")
        add_text(parts, text_x, 55, item["subtitle"], "ui cert-subtitle-mobile")
        add_text(parts, text_x, 76, item["status"], "cert-status")
        return svg_close(parts)
    # Desktop is narrower than before (425 -> 390) so 2 cards reliably share a
    # row without an HTML width attribute (see responsive_picture). The
    # card-bg rect stops well short of the SVG's own width so the two cards
    # get a visible gap between them in the rendered README, since adjacent
    # <picture> tags are joined with no markup space between them.
    width, height = 390, 84
    card_width = 376
    parts = svg_open(width, height, theme)
    parts.append(f'<rect class="card-bg card-border" x="1" y="5" width="{card_width}" height="74" rx="9"/>')
    add_image(parts, 15, 28, item["logo_width"], item["logo_height"], item["logo"], theme)
    text_x = 130
    add_text(parts, text_x, 32, wrap_words(item["title"], 26, 1)[0], "ui cert-title")
    add_text(parts, text_x, 53, wrap_words(item["subtitle"], 38, 1)[0], "ui cert-subtitle")
    add_text(parts, text_x, 71, item["status"], "cert-status")
    return svg_close(parts)


def generate_header(title: str, layout: str, theme: str) -> str:
    mobile = layout in PHONE_WIDTHS
    width = PHONE_WIDTHS.get(layout, COMPACT_ROW_WIDTH if layout == "compact" else 880)
    parts = svg_open(width, 52 if mobile else 42, theme)
    section_header(parts, title, width, mobile)
    return svg_close(parts)


def responsive_picture(name: str, alt: str, url: str | None = None, *, lang: str = "en") -> str:
    # GitHub replaces the entire media query for manual themes. Give the
    # opposite theme a zero-size source, leaving all width queries intact.
    base = f"./assets/generated/{name}"
    empty = "./assets/empty.svg"
    pictures = []
    for theme, opposite in (("light", "dark"), ("dark", "light")):
        sources = [f'<source media="(prefers-color-scheme: {opposite})" srcset="{empty}">']
        for layout, minimum in BREAKPOINTS.items():
            sources.append(f'<source media="(min-width: {minimum}px)" srcset="{base}-{layout}-{theme}.svg">')
        # Only one fallback and one accessible name, even without picture support.
        if theme == "light":
            image = f'<img src="{base}-small-light.svg" alt="{esc(alt)}" lang="{esc(lang)}">'
        else:
            sources.append(f'<source srcset="{base}-small-dark.svg">')
            image = f'<img src="{empty}" alt="">'
        pictures.append(f'<picture>{"".join(sources)}{image}</picture>')
    pair = "".join(pictures)
    return f'<a href="{esc(url)}">{pair}</a>' if url else pair


def project_name(section: str, item: dict[str, Any], index: int) -> str:
    if section == "featured":
        return f"featured-card-{index}"
    return item.get("generated_name", f"current-{index}")


SECTIONS = (("featured", "Featured work", 3), ("current", "Other work", 2))


def generate_readme(profile: dict[str, Any], assets: dict[str, str] | None = None) -> str:
    meta = profile["meta"]
    lines = [
        '<div align="center">',
        responsive_picture("hero", f'{meta["name"]}. {meta["headline"]} {meta["introduction"]}'),
    ]
    status = [
        responsive_picture(f"status-{i}", f'{item["label"].title()} — {item["value"].replace(" @ ", " at ")}',
                           item.get("url")) for i, item in enumerate(profile["status"])
    ]
    contacts = [
        responsive_picture(f'contact-{item["label"].lower()}',
                           f'{contact_label(item)} — {item["value"]}', item["url"])
        for item in profile["contacts"]
    ]
    lines += ['<div align="center">' + "".join(status) + '</div>', '</div>', '', '<br>', '',
              '<p align="center">' + "&#8194;".join(contacts) + '</p>', '']

    for section, heading, columns in SECTIONS:
        lines += ['<div align="center">', responsive_picture(f"{section}-header", heading)]
        cards = [
            responsive_picture(project_name(section, item, i),
                               f'{item["title"]} — {item["category"]}. {item["description"]}',
                               item.get("url"), lang=item.get("lang", "en"))
            for i, item in enumerate(profile[section])
        ]
        for start in range(0, len(cards), columns):
            lines.append('<div align="center">' + "".join(cards[start:start + columns]) + '</div>')
        lines += ['</div>', '']

    if profile.get("certifications"):
        lines += [responsive_picture("certifications-header", "Certifications I'm pursuing."), '<p align="center">']
        for i, item in enumerate(profile["certifications"]):
            lines.append(responsive_picture(f"cert-{i}", f'{item["title"]}. {item["subtitle"]}. {item["status"]}'))
        lines += ['</p>', '']
    if profile.get("statistics"):
        lines += [responsive_picture("statistics-header", "GitHub profile statistics."),
                  f'<img src="./{profile["statistics"]["path"]}" width="100%" alt="GitHub profile statistics">', '']

    lines += ['<br>', '', '<details>', '<summary>Accessible text version</summary>', '',
              f'## {meta["name"]}', '', meta["headline"], '', meta["introduction"], '']
    for item in profile["status"]:
        value = item["value"]
        if item.get("url"):
            value = f'[{value}]({item["url"]})'
        lines.append(f'- **{item["label"].capitalize()}** · {value}')
    lines += ['', ' · '.join(f'[{contact_label(item)} ({item["value"]})]({item["url"]})'
                            for item in profile["contacts"]), '']
    for section, heading, _ in SECTIONS:
        lines += [f"## {heading}", ""]
        for item in profile[section]:
            title = f'[{item["title"]}]({item["url"]})' if item.get("url") else item["title"]
            lines += [f'### {title}', '']
            if item.get("lang"):
                lang = esc(item["lang"])
                lines += [f'*{item["category"]}*', '',
                          f'<p lang="{lang}">{esc(item["description"])}</p>', '']
            else:
                lines += [f'*{item["category"]}*', '', item["description"], '']
    if profile.get("certifications"):
        lines.append("## Certifications I'm pursuing")
        for item in profile["certifications"]:
            lines.append(f'- [{item["title"]}]({item["url"]}) — {item["subtitle"]} — **{item["status"]}**')
    lines += ['</details>', '', '<!-- Generated from profile.yml. Edit profile.yml, then run python scripts/build_profile.py. -->', '']
    # GitHub drops the query string when redirecting /raw/ to its CDN.
    # Use immutable paths for different image bytes, including layout-only edits.
    if assets is None:
        assets = generate_assets(profile)
    filenames = {path.split("-", 1)[1]: path for path in assets}
    return re.sub(r'(?<=\./assets/generated/)[a-z0-9-]+\.svg',
                  lambda match: filenames[match[0]], "\n".join(lines))


def contact_label(item: dict[str, Any]) -> str:
    return "LinkedIn" if item["label"] == "LINKEDIN" else item["label"].capitalize()


def render_svg_string(svg_text: str, width: int, background: str) -> Image.Image:
    # cairosvg's text antialiasing produces color-fringed glyph edges (a subpixel/LCD
    # artifact) when rasterized directly at the target size. Supersampling and
    # downscaling with a quality filter blends those fringes back into neutral gray.
    supersample = 6
    raw_png = cairosvg.svg2png(bytestring=svg_text.encode("utf-8"), output_width=width * supersample)
    rendered = Image.open(io.BytesIO(raw_png)).convert("RGBA")
    rendered = rendered.resize((width, round(rendered.height / supersample)), Image.LANCZOS)
    bg = Image.new("RGBA", rendered.size, background)
    bg.alpha_composite(rendered)
    return bg.convert("RGB")


def render_svg_file(path: Path, width: int, background: str) -> Image.Image:
    return render_svg_string(path.read_text(encoding="utf-8"), width, background)


def stack_images(images: list[Image.Image], width: int, margin: int, gap: int, output: Path, background: str) -> None:
    height = margin * 2 + sum(i.height for i in images) + gap * (len(images) - 1)
    canvas = Image.new("RGB", (width + margin * 2, height), background)
    y = margin
    for image in images:
        canvas.paste(image, (margin, y))
        y += image.height + gap
    canvas.save(output, optimize=True)


def artwork_rows(profile: dict[str, Any], layout: str, theme: str):
    """Single render path for the README, the accessible card order and PNG previews."""
    mobile = layout in PHONE_WIDTHS
    width = PHONE_WIDTHS.get(layout, MOBILE_WIDTH)
    yield {"hero": generate_hero(profile, mobile, theme, compact=layout == "compact", width=width)}
    yield {f"status-{i}": generate_status_card(item, i, layout, theme)
           for i, item in enumerate(profile["status"])}
    yield {f'contact-{item["label"].lower()}': generate_contact_card(item, mobile, theme, width=width)
           for item in profile["contacts"]}
    for section, heading, columns in SECTIONS:
        yield {f"{section}-header": generate_header(heading.lower(), layout, theme)}
        for start in range(0, len(profile[section]), columns):
            items = profile[section][start:start + columns]
            names = [project_name(section, item, i) for i, item in enumerate(items, start)]
            if len(set(names)) != len(names):
                raise ValueError(f"Duplicate asset names: {names}")
            cards = project_row(items, layout, theme, featured=section == "featured")
            yield dict(zip(names, cards, strict=True))
    if profile.get("certifications"):
        yield {"certifications-header": generate_header("certifications i'm pursuing", layout, theme)}
        for i, item in enumerate(profile["certifications"]):
            yield {f"cert-{i}": generate_cert_card(item, mobile, theme)}
    if profile.get("statistics"):
        yield {"statistics-header": generate_header("github profile statistics", layout, theme)}


def generate_previews(profile: dict[str, Any]) -> None:
    DOCS.mkdir(parents=True, exist_ok=True)
    for theme in THEMES:
        bg = THEMES[theme]["preview_bg"]
        for layout, width in (("desktop", 880), ("mobile", MOBILE_WIDTH)):
            images = []
            for row in artwork_rows(profile, layout, theme):
                cards = [render_svg_string(svg, min(width, int(re.search(r'width="(\d+)"', svg)[1])), bg)
                         for svg in row.values()]
                if layout == "mobile":
                    images.extend(cards)
                    continue
                gap = 8 if next(iter(row)).startswith("contact-") else 0
                x = (width - sum(card.width for card in cards) - gap * (len(cards) - 1)) // 2
                canvas = Image.new("RGB", (width, max(card.height for card in cards)), bg)
                for card in cards:
                    canvas.paste(card, (x, 0))
                    x += card.width + gap
                images.append(canvas)
            if profile.get("statistics"):
                images.append(render_svg_file(ROOT / profile["statistics"]["path"], width, bg))
            stack_images(images, width, 24 if layout == "desktop" else 15, 10,
                         DOCS / f"preview-{layout}-{theme}.png", bg)


def update_contents() -> None:
    # Keep local environments, logs and scratch files out of the public manifest.
    folders = (".github", "assets", "docs", "profile-summary-card-output", "scripts")
    files = [
        path.name for path in ROOT.iterdir()
        if path.is_file() and (path.name in {".editorconfig", ".gitattributes", ".gitignore", "LICENSE"}
                               or path.suffix in {".md", ".txt", ".yml"})
    ]
    for folder in folders:
        files.extend(path.relative_to(ROOT).as_posix() for path in (ROOT / folder).rglob("*")
                     if path.is_file() and "__pycache__" not in path.parts and path.suffix not in {".pyc", ".log"}
                     and not path.name.startswith("."))
    files.sort()
    (ROOT / "REPOSITORY-CONTENTS.txt").write_text("\n".join(files) + "\n", encoding="utf-8", newline="\n")


def generate_assets(profile: dict[str, Any]) -> dict[str, str]:
    assets = {}
    if len({c["label"].lower() for c in profile["contacts"]}) != len(profile["contacts"]):
        raise ValueError("Contact labels must be unique")
    for layout in (*BREAKPOINTS, "small"):
        for theme in THEMES:
            suffix = f"{layout}-{theme}"
            for row in artwork_rows(profile, layout, theme):
                for name, content in row.items():
                    if not re.fullmatch(r"[a-z0-9-]+", name):
                        raise ValueError(f"Invalid asset name: {name}")
                    path = f"{name}-{suffix}.svg"
                    if path in assets:
                        raise ValueError(f"Duplicate asset: {path}")
                    assets[path] = content
    return {f"{sha256(svg.encode()).hexdigest()[:12]}-{path}": svg for path, svg in assets.items()}


def save_generated(profile: dict[str, Any]) -> None:
    assets = generate_assets(profile)
    readme = generate_readme(profile, assets)
    GENERATED.mkdir(parents=True, exist_ok=True)
    for name, content in assets.items():
        (GENERATED / name).write_text(content, encoding="utf-8", newline="\n")
    (ROOT / "README.md").write_text(readme, encoding="utf-8", newline="\n")
    for path in GENERATED.glob("*.svg"):
        if path.name not in assets:
            path.unlink()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-preview", action="store_true")
    args = parser.parse_args()
    profile = load_profile()
    save_generated(profile)
    if not args.no_preview:
        generate_previews(profile)
    update_contents()
    print("Profile generated successfully.")


if __name__ == "__main__":
    main()
