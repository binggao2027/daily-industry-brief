#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把当天采集好的 items.json 渲染成可发布的 H5 简报页面（白标：品牌/配色来自 brand.json）。

用法（在工作区目录下执行，工作区里放着 config.json / brand.json / digest/）：
  python <skill>/scripts/build_digest.py --items digest/items/2026-12-18.json \
      --md digest/archive/2026-12-18.md
  python <skill>/scripts/build_digest.py --items items.json --out /tmp/preview.html

默认读取：
  brand  : <工作区>/brand.json，没有则用技能自带的 assets/default-brand.json
  config : <工作区>/config.json（仅用于取推送时间 schedule.send，可缺省）

输出默认：<工作区>/digest/pages/<items.date>.html
"""
import argparse
import base64
import html
import json
import mimetypes
import os
import re
import sys
from datetime import datetime
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
ASSETS = SKILL_DIR / "assets"
DEFAULT_BRAND_FILE = ASSETS / "default-brand.json"
TEMPLATE_FILE = ASSETS / "template.html"

WEEKDAYS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
FALLBACK_COLORS = {
    "primary": "#3D5AFE",
    "deep": "#141C4F",
    "accent": "#FFB020",
    "ink": "#0F172A",
    "muted": "#5B6478",
    "bg": "#F2F4FA",
    "line": "#E6E9F2",
}
HEX_RE = re.compile(r"^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def configure_stdio():
    for stream in (sys.stdout, sys.stderr):
        if stream is not None:
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def esc(value):
    return html.escape("" if value is None else str(value), quote=True)


def load_json(path, what):
    p = Path(path)
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ValueError(f"{what} 不存在: {p}")
    except json.JSONDecodeError as e:
        raise ValueError(f"{what} 不是合法 JSON ({p}): {e}")


def norm_hex(value, fallback):
    value = str(value or "").strip()
    if not HEX_RE.match(value):
        return fallback
    if len(value) == 4:
        value = "#" + "".join(ch * 2 for ch in value[1:])
    return value.lower()


def resolve_colors(brand):
    raw = brand.get("colors") or {}
    colors = {k: norm_hex(raw.get(k), v) for k, v in FALLBACK_COLORS.items()}
    colors["tint"] = colors["primary"] + "14"
    return colors


def resolve_logo(raw, home):
    """返回可直接放进 img src 的地址（本地文件转 data URI）；无/无效返回 None。"""
    raw = str(raw or "").strip()
    if not raw:
        return None
    if raw.lower().startswith(("http://", "https://")):
        return raw
    p = Path(raw)
    if not p.is_absolute():
        p = home / p
    if not p.is_file():
        print(f"[警告] brand.logo 文件不存在，已改用内置标识: {p}", file=sys.stderr)
        return None
    mime = "image/svg+xml" if p.suffix.lower() == ".svg" else (mimetypes.guess_type(p.name)[0] or "image/png")
    data = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{data}"


def hero_logo_html(brand, home):
    src = resolve_logo(brand.get("logo"), home)
    if src:
        return " custom", f'<img src="{esc(src)}" alt="{esc(brand.get("name", ""))}">'
    svg = (
        '<svg viewBox="0 0 64 64" width="24" height="24" aria-hidden="true">'
        '<rect x="13" y="15" width="38" height="6.5" rx="3.25" fill="#fff"/>'
        '<rect x="13" y="27" width="25" height="6.5" rx="3.25" fill="#fff" opacity=".8"/>'
        '<rect x="13" y="39" width="19" height="6.5" rx="3.25" fill="#fff" opacity=".62"/>'
        '<circle cx="46" cy="42.5" r="6.6" fill="var(--accent)"/>'
        '</svg>'
    )
    return "", svg


def footer_logo_html(brand, home):
    src = resolve_logo(brand.get("logo"), home)
    if src:
        return f'<img src="{esc(src)}" alt="{esc(brand.get("name", ""))}">'
    return (
        '<svg viewBox="0 0 64 64" width="38" height="38" aria-hidden="true">'
        '<defs><linearGradient id="brief-mark-g" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="var(--brand)"/><stop offset="1" stop-color="var(--deep)"/>'
        '</linearGradient></defs>'
        '<rect width="64" height="64" rx="18" fill="url(#brief-mark-g)"/>'
        '<rect x="15" y="19" width="34" height="6" rx="3" fill="#fff"/>'
        '<rect x="15" y="30" width="22" height="6" rx="3" fill="#fff" opacity=".82"/>'
        '<rect x="15" y="41" width="17" height="6" rx="3" fill="#fff" opacity=".65"/>'
        '<circle cx="45" cy="44" r="6.2" fill="var(--accent)"/>'
        '</svg>'
    )


def safe_url(raw):
    url = str(raw or "").strip()
    if not url.lower().startswith(("http://", "https://")):
        raise ValueError(f"url 必须是 http/https 链接: {url[:80]!r}")
    return esc(url)


def short_date(raw):
    s = str(raw or "").strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}$", s):
        return s[5:]
    return s or "--"


def validate_items(data):
    if not isinstance(data, dict):
        raise ValueError("items 文件顶层必须是 JSON 对象")
    date = str(data.get("date") or "").strip()
    try:
        dt = datetime.strptime(date, "%Y-%m-%d")
    except ValueError:
        raise ValueError(f"items.date 必须是 YYYY-MM-DD，当前: {date!r}")
    weekday = str(data.get("weekday") or "").strip() or WEEKDAYS[dt.weekday()]
    sections = data.get("sections") or data.get("categories")
    if not isinstance(sections, list) or not sections:
        raise ValueError("items.sections 必须是非空数组")
    clean_sections = []
    total = 0
    for si, sec in enumerate(sections, 1):
        if not isinstance(sec, dict):
            raise ValueError(f"sections[{si}] 必须是对象")
        name = str(sec.get("name") or "").strip()
        if not name:
            raise ValueError(f"sections[{si}] 缺少 name")
        items = sec.get("items") or []
        if not isinstance(items, list):
            raise ValueError(f"sections[{si}].items 必须是数组")
        clean_items = []
        for ii, it in enumerate(items, 1):
            if not isinstance(it, dict):
                raise ValueError(f"sections[{si}].items[{ii}] 必须是对象")
            where = f"sections[{si}]({name}).items[{ii}]"
            title = str(it.get("title") or "").strip()
            summary = str(it.get("summary") or "").strip()
            source = str(it.get("source") or "").strip()
            if not title:
                raise ValueError(f"{where} 缺少 title")
            if not summary:
                raise ValueError(f"{where} 缺少 summary")
            if not source:
                raise ValueError(f"{where} 缺少 source")
            url = str(it.get("url") or "").strip()
            if not url.lower().startswith(("http://", "https://")):
                raise ValueError(f"{where} 的 url 必须是 http/https 链接")
            clean_items.append({
                "date": str(it.get("date") or "").strip(),
                "source": source,
                "title": title,
                "summary": summary,
                "url": url,
            })
        if clean_items:
            clean_sections.append({
                "name": name,
                "en": str(sec.get("en") or "").strip(),
                "items": clean_items,
            })
            total += len(clean_items)
    if not clean_sections or total == 0:
        raise ValueError("没有任何条目，无法生成简报")
    return {
        "date": date,
        "weekday": weekday,
        "title": str(data.get("title") or "").strip(),
        "sections": clean_sections,
        "count": total,
    }


def render_card(no, item):
    return (
        '      <article class="card">\n'
        f'        <div class="card-meta"><span class="card-date">{esc(short_date(item["date"]))}</span>'
        f'<span class="card-src">{esc(item["source"])}</span>'
        f'<span class="card-no">{no:02d}</span></div>\n'
        f'        <h3>{esc(item["title"])}</h3>\n'
        f'        <p>{esc(item["summary"])}</p>\n'
        '        <div class="card-foot"><a class="read" href="' + safe_url(item["url"]) + '" target="_blank" rel="noopener noreferrer">阅读原文'
        '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5.5l6.5 6.5L9 18.5" fill="none" stroke="#fff" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg>'
        '</a></div>\n'
        '      </article>'
    )


def render_sections(sections):
    blocks = []
    no = 0
    for si, sec in enumerate(sections, 1):
        cards = []
        for item in sec["items"]:
            no += 1
            cards.append(render_card(no, item))
        en = f'<span class="sec-en">{esc(sec["en"])}</span>' if sec["en"] else ""
        blocks.append(
            '    <section class="section">\n'
            '      <div class="sec-head">\n'
            f'        <span class="sec-no">{si:02d}</span>\n'
            f'        <h2>{esc(sec["name"])}</h2>\n'
            f'        {en}\n'
            '        <span class="sec-line"></span>\n'
            f'        <span class="sec-count">{len(sec["items"])} 条</span>\n'
            '      </div>\n'
            '      <div class="cards">\n'
            + "\n".join(cards) + "\n"
            '      </div>\n'
            '    </section>'
        )
    return "\n".join(blocks)


def build_markdown(brand, meta):
    lines = []
    title = meta["title"] or brand.get("name", "")
    lines.append(f"# {brand.get('name', '')} · {title} {meta['date']}（{meta['weekday']}）")
    lines.append("")
    names = "、".join(s["name"] for s in meta["sections"])
    lines.append(f"> 今日 {meta['count']} 条行业动态，涵盖{names}。每条均可点击「阅读原文」查看来源。")
    lines.append("")
    no = 0
    for si, sec in enumerate(meta["sections"], 1):
        head = f"## {si:02d} {sec['name']}" + (f" · {sec['en']}" if sec["en"] else "")
        lines.append(head)
        lines.append("")
        for item in sec["items"]:
            no += 1
            lines.append(f"### {no:02d}. {item['title']}")
            lines.append("")
            meta_bits = []
            if item["date"]:
                meta_bits.append(f"日期：{short_date(item['date'])}")
            meta_bits.append(f"来源：{item['source']}")
            lines.append("　".join(meta_bits))
            lines.append("")
            lines.append(item["summary"])
            lines.append("")
            lines.append(f"[阅读原文]({item['url']})")
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def build_html(items_data, brand, push_time, home, template_file=TEMPLATE_FILE):
    meta = validate_items(items_data)
    colors = resolve_colors(brand)
    brand = dict(brand or {})
    brand_name = str(brand.get("name") or "每日行业简报").strip()
    brand_en = str(brand.get("en") or "").strip()
    title = meta["title"] or brand_name
    tagline = str(brand.get("tagline") or "").strip()
    footer_note = str(brand.get("footer_note") or "").strip()
    copyright_text = str(brand.get("copyright") or "").strip() or f"© {meta['date'][:4]} {brand_name}"

    hero_cls, hero_logo = hero_logo_html(brand, home)
    footer_logo = footer_logo_html(brand, home)
    doc_title = brand_name if title == brand_name else f"{brand_name} · {title}"

    tpl = Path(template_file).read_text(encoding="utf-8")
    values = {
        "C_PRIMARY": colors["primary"],
        "C_PRIMARY_TINT": colors["tint"],
        "C_DEEP": colors["deep"],
        "C_ACCENT": colors["accent"],
        "C_INK": colors["ink"],
        "C_MUTED": colors["muted"],
        "C_BG": colors["bg"],
        "C_LINE": colors["line"],
        "DOC_TITLE": esc(doc_title),
        "HERO_LOGO_CLASS": hero_cls,
        "HERO_LOGO": hero_logo,
        "BRAND_EN": esc(brand_en),
        "BRAND_NAME": esc(brand_name),
        "DATE_DOT": esc(meta["date"].replace("-", ".")),
        "WEEKDAY": esc(meta["weekday"]),
        "TITLE": esc(title),
        "TAGLINE": esc(tagline),
        "COUNT": str(meta["count"]),
        "SECTION_COUNT": str(len(meta["sections"])),
        "PUSH_TIME": esc(push_time),
        "FOOTER_LOGO": footer_logo,
        "FOOTER_NOTE": esc(footer_note),
        "COPYRIGHT": esc(copyright_text),
    }
    out = tpl
    for key, val in values.items():
        out = out.replace("{{" + key + "}}", val)
    # 用户内容最后替换，避免正文里出现 {{...}} 被二次替换
    out = out.replace("{{SECTIONS}}", render_sections(meta["sections"]))
    meta.update({"brand_name": brand_name, "title": title, "doc_title": doc_title})
    return out, meta


def main(argv=None):
    configure_stdio()
    ap = argparse.ArgumentParser(description="把 items.json 渲染成 H5 行业简报")
    ap.add_argument("--items", required=True, help="items JSON 路径")
    ap.add_argument("--out", help="输出 HTML 路径（默认 <home>/digest/pages/<date>.html）")
    ap.add_argument("--md", help="同时输出 Markdown 归档路径（可选）")
    ap.add_argument("--brand", help="brand.json 路径（默认 <home>/brand.json → 内置默认）")
    ap.add_argument("--config", help="config.json 路径（默认 <home>/config.json）")
    ap.add_argument("--home", help="工作区目录（默认环境变量 BRIEF_HOME 或当前目录）")
    ap.add_argument("--push-time", help="覆盖页面上的推送时间，如 08:30")
    args = ap.parse_args(argv)

    try:
        home = Path(args.home).resolve() if args.home else Path(os.environ.get("BRIEF_HOME") or os.getcwd()).resolve()
        brand_path = Path(args.brand) if args.brand else (home / "brand.json" if (home / "brand.json").is_file() else DEFAULT_BRAND_FILE)
        brand = load_json(brand_path, "品牌配置")
        config = {}
        cfg_path = Path(args.config) if args.config else home / "config.json"
        if cfg_path.is_file():
            config = load_json(cfg_path, "配置文件")
        push_time = (args.push_time or str((config.get("schedule") or {}).get("send") or "08:30")).strip() or "08:30"

        items_data = load_json(args.items, "items 文件")
        out_html, meta = build_html(items_data, brand, push_time, home)

        out_path = Path(args.out) if args.out else home / "digest" / "pages" / f"{meta['date']}.html"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(out_html, encoding="utf-8")

        info = f"日期 {meta['date']} {meta['weekday']} | {meta['count']} 条 | {len(meta['sections'])} 个板块 | 品牌: {meta['brand_name']} | 推送时间 {push_time}"
        print(f"[OK] 已生成 {out_path}")
        print(f"     {info} | {len(out_html.encode('utf-8'))} 字节")
        if args.md:
            md_path = Path(args.md)
            md_path.parent.mkdir(parents=True, exist_ok=True)
            md_path.write_text(build_markdown(brand, meta), encoding="utf-8")
            print(f"[OK] 已生成归档 {md_path}")
        return 0
    except ValueError as e:
        print(f"[错误] {e}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"[错误] 生成失败: {type(e).__name__}: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
