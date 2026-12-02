#!/usr/bin/env python3
"""
binnamoo.com — 정적 사이트 생성기 (Python 표준 라이브러리만 사용)

    python3 build.py

content/ 의 글·사진과 static/ 의 자산을 읽어 dist/ 에 완성된 HTML 을 씁니다.
외부 패키지가 없어 Cloudflare Pages 에서 그대로 실행됩니다.
"""

from __future__ import annotations

import html
import json
import re
import shutil
import struct
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / "content"
STATIC = ROOT / "static"
DIST = ROOT / "dist"

SITE_NAME = "binnamoo"

# 프린트 문의(인화 판매) 화면 스위치.
# 2026-12-03 영우 님 요청("프린트 메뉴는 나중에 넣어야할 것 같아")으로 잠시 꺼 두었습니다.
# 다시 켜려면 True 로 바꾸고 python3 build.py — 버튼·안내·문의 폼이 그대로 돌아옵니다.
# (사진의 print_available, 사이트 설정의 print · contact 값은 content/site.json 에 그대로 남겨 두었습니다.)
PRINT_ENABLED = False


# --------------------------------------------------------------------------
# 작은 도구들
# --------------------------------------------------------------------------
def e(value) -> str:
    """HTML 이스케이프 (None 은 빈 문자열)."""
    if value is None:
        return ""
    return html.escape(str(value), quote=True)


def attr(value) -> str:
    return e(value)


def strip_tags(value: str) -> str:
    return re.sub(r"<[^>]+>", "", value).strip()


def plain(value: str, limit: int | None = None) -> str:
    text = re.sub(r"\s+", " ", strip_tags(value or "")).strip()
    if limit and len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return text


def parse_date(value) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M", "%Y.%m.%d", "%Y/%m/%d", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", text)
    if m:
        return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return None


def korean_date(value) -> str:
    d = parse_date(value)
    if d is None:
        return e(value)
    return f"{d.year}. {d.month:02d}. {d.day:02d}"


def iso_date(value) -> str:
    d = parse_date(value)
    return d.strftime("%Y-%m-%d") if d else ""


# --------------------------------------------------------------------------
# YAML front matter (Sveltia/Decap CMS 가 쓰는 범위만 지원)
# --------------------------------------------------------------------------
def _yaml_scalar(raw: str):
    value = raw.strip()
    if value == "":
        return None
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        if value[0] == '"':
            try:
                return json.loads(value)
            except json.JSONDecodeError:
                return value[1:-1]
        return value[1:-1].replace("''", "'")
    low = value.lower()
    if low in ("true", "yes", "on"):
        return True
    if low in ("false", "no", "off"):
        return False
    if low in ("null", "~"):
        return None
    # 흔한 인라인 목록: [a, b]
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        if not inner:
            return []
        return [_yaml_scalar(part) for part in inner.split(",")]
    return value


def parse_yaml_block(lines: list[str]) -> dict:
    data: dict = {}
    i = 0
    total = len(lines)
    while i < total:
        raw = lines[i]
        if not raw.strip() or raw.lstrip().startswith("#"):
            i += 1
            continue
        if ":" not in raw:
            i += 1
            continue
        key, _, rest = raw.partition(":")
        key = key.strip()
        rest = rest.strip()

        # 블록 스칼라 (| 또는 >)
        if rest in ("|", "|-", "|+", ">", ">-", ">+"):
            style = rest[0]
            i += 1
            block: list[str] = []
            while i < total and (lines[i].startswith(" ") or lines[i].strip() == ""):
                block.append(lines[i])
                i += 1
            indents = [len(b) - len(b.lstrip(" ")) for b in block if b.strip()]
            cut = min(indents) if indents else 0
            body = [b[cut:] if b.strip() else "" for b in block]
            if style == "|":
                data[key] = "\n".join(body).rstrip("\n")
            else:
                folded: list[str] = []
                for b in body:
                    if b == "":
                        folded.append("\n")
                    elif folded and folded[-1] not in ("\n",):
                        folded.append(" " + b)
                    else:
                        folded.append(b)
                data[key] = "".join(folded).strip()
            continue

        # 목록
        if rest == "":
            items: list = []
            j = i + 1
            while j < total:
                nxt = lines[j]
                if not nxt.strip():
                    j += 1
                    continue
                if nxt.lstrip().startswith("- "):
                    items.append(_yaml_scalar(nxt.lstrip()[2:]))
                    j += 1
                    continue
                break
            if items:
                data[key] = items
                i = j
                continue
            data[key] = None
            i += 1
            continue

        data[key] = _yaml_scalar(rest)
        i += 1
    return data


def read_entry(path: Path) -> tuple[dict, str]:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end is None:
        return {}, text
    meta = parse_yaml_block(lines[1:end])
    body = "\n".join(lines[end + 1:]).lstrip("\n")
    return meta, body


# --------------------------------------------------------------------------
# 마크다운 (글에 필요한 최소 범위)
# --------------------------------------------------------------------------
def inline_md(text: str) -> str:
    out = e(text)
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    out = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", out)
    out = re.sub(r"(?<![\*\w])\*([^*\n]+)\*(?![\*\w])", r"<em>\1</em>", out)
    out = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', out)
    return out


IMG_RE = re.compile(r'^!\[([^\]]*)\]\(([^)\s]+)\)$')


def md_to_html(text: str) -> str:
    lines = (text or "").replace("\r\n", "\n").split("\n")
    blocks: list[str] = []
    buffer: list[str] = []

    def flush_paragraph() -> None:
        if not buffer:
            return
        chunk = " ".join(line.strip() for line in buffer).strip()
        buffer.clear()
        if not chunk:
            return
        m = IMG_RE.match(chunk)
        if m:
            blocks.append(
                f'<figure class="prose__figure"><img src="{attr(m.group(2))}" '
                f'alt="{attr(m.group(1))}" loading="lazy"></figure>'
            )
            return
        blocks.append(f"<p>{inline_md(chunk)}</p>")

    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            flush_paragraph()
            i += 1
            continue

        if re.match(r"^(---|\*\*\*|___)$", stripped):
            flush_paragraph()
            blocks.append('<hr class="prose__rule">')
            i += 1
            continue

        heading = re.match(r"^(#{2,4})\s+(.*)$", stripped)
        if heading:
            flush_paragraph()
            level = len(heading.group(1))
            blocks.append(f"<h{level}>{inline_md(heading.group(2))}</h{level}>")
            i += 1
            continue

        if stripped.startswith("> "):
            flush_paragraph()
            quote: list[str] = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote.append(lines[i].strip().lstrip(">").strip())
                i += 1
            blocks.append(f"<blockquote><p>{inline_md(' '.join(quote))}</p></blockquote>")
            continue

        if re.match(r"^[-*]\s+", stripped):
            flush_paragraph()
            items: list[str] = []
            while i < len(lines) and re.match(r"^[-*]\s+", lines[i].strip()):
                items.append(f"<li>{inline_md(lines[i].strip()[2:].strip())}</li>")
                i += 1
            blocks.append("<ul>" + "".join(items) + "</ul>")
            continue

        if re.match(r"^\d+[.)]\s+", stripped):
            flush_paragraph()
            items = []
            while i < len(lines) and re.match(r"^\d+[.)]\s+", lines[i].strip()):
                items.append(f"<li>{inline_md(re.sub(r'^\d+[.)]\s+', '', lines[i].strip()))}</li>")
                i += 1
            blocks.append("<ol>" + "".join(items) + "</ol>")
            continue

        buffer.append(line)
        i += 1

    flush_paragraph()
    return "\n".join(blocks)


def poem_to_html(text: str) -> str:
    text = (text or "").replace("\r\n", "\n").strip("\n")
    stanzas = re.split(r"\n\s*\n", text)
    out: list[str] = []
    for stanza in stanzas:
        lines = [line.rstrip() for line in stanza.split("\n") if line.strip() != ""]
        if not lines:
            continue
        out.append('<p class="stanza">' + "<br>\n".join(inline_md(line) for line in lines) + "</p>")
    return "\n".join(out)


def excerpt(body: str, limit: int = 140) -> str:
    text = strip_tags(md_to_html(body or ""))
    return plain(text, limit)


# --------------------------------------------------------------------------
# 슬러그 (한글 제목 → 로마자 주소)
# --------------------------------------------------------------------------
CHO = ["g", "kk", "n", "d", "tt", "r", "m", "b", "pp", "s", "ss", "", "j", "jj", "ch", "k", "t", "p", "h"]
JUNG = ["a", "ae", "ya", "yae", "eo", "e", "yeo", "ye", "o", "wa", "wae", "oe", "yo", "u", "wo", "we", "wi", "yu", "eu", "ui", "i"]
JONG = ["", "k", "k", "k", "n", "n", "n", "t", "l", "k", "m", "l", "l", "l", "p", "l", "m", "p", "p", "t", "t", "ng", "t", "t", "k", "t", "p", "t"]


def romanize(text: str) -> str:
    out: list[str] = []
    for ch in text:
        code = ord(ch)
        if 0xAC00 <= code <= 0xD7A3:
            code -= 0xAC00
            out.append(CHO[code // 588] + JUNG[(code % 588) // 28] + JONG[code % 28])
        else:
            out.append(ch)
    return "".join(out)


def slugify(text: str) -> str:
    base = romanize(text or "").lower()
    base = re.sub(r"[^a-z0-9]+", "-", base).strip("-")
    base = re.sub(r"-{2,}", "-", base)
    return base[:60].strip("-")


def unique_slug(candidate: str, taken: set[str], fallback: str) -> str:
    slug = candidate or fallback
    if slug not in taken:
        taken.add(slug)
        return slug
    n = 2
    while f"{slug}-{n}" in taken:
        n += 1
    slug = f"{slug}-{n}"
    taken.add(slug)
    return slug


# --------------------------------------------------------------------------
# 이미지 크기 (width/height 속성으로 레이아웃 흔들림 방지)
# --------------------------------------------------------------------------
def image_size(rel_path: str) -> tuple[int, int] | None:
    if not rel_path:
        return None
    clean = rel_path.split("?")[0]
    if not clean.startswith("/"):
        return None
    target = STATIC / clean.lstrip("/")
    try:
        with target.open("rb") as fh:
            head = fh.read(24)
            if head[:2] == b"\xff\xd8":
                fh.seek(2)
                while True:
                    marker = fh.read(2)
                    if len(marker) < 2 or marker[0] != 0xFF:
                        return None
                    code = marker[1]
                    if code in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                        fh.read(3)
                        height, width = struct.unpack(">HH", fh.read(4))
                        return width, height
                    if code in (0xD8, 0xD9) or 0xD0 <= code <= 0xD7:
                        continue
                    length = struct.unpack(">H", fh.read(2))[0]
                    fh.seek(length - 2, 1)
            if head[:8] == b"\x89PNG\r\n\x1a\n":
                fh.seek(16)
                width, height = struct.unpack(">II", fh.read(8))
                return width, height
    except OSError:
        return None
    return None


# --------------------------------------------------------------------------
# 콘텐츠 읽기
# --------------------------------------------------------------------------
class Collection:
    def __init__(self, name: str, folder: str, label: str):
        self.name = name
        self.folder = folder
        self.label = label
        self.items: list[dict] = []
        self.by_slug: dict[str, dict] = {}

    def load(self) -> None:
        directory = CONTENT / self.folder
        if not directory.exists():
            return
        taken: set[str] = set()
        raw: list[dict] = []
        for path in sorted(directory.glob("*.md")):
            meta, body = read_entry(path)
            meta = dict(meta)
            meta["_file"] = path.name
            meta["_body"] = body
            title = (meta.get("title") or path.stem).strip()
            meta["title"] = title
            dt = parse_date(meta.get("date"))
            meta["_date"] = dt
            raw.append(meta)

        raw.sort(key=lambda m: (m["_date"] or datetime(1900, 1, 1)), reverse=True)
        for index, meta in enumerate(raw):
            fallback = f"{self.name[:-1] if self.name.endswith('s') else self.name}-{iso_date(meta.get('_date')) or index + 1}"
            explicit = str(meta.get("slug") or "").strip()
            meta["slug"] = unique_slug(slugify(explicit) if explicit else slugify(meta["title"]), taken, fallback)
            meta["url"] = f"/{self.folder}/{meta['slug']}/"
            meta["no"] = len(raw) - index
            if meta.get("image"):
                size = image_size(str(meta["image"]))
                meta["_w"], meta["_h"] = size if size else (None, None)
            self.items.append(meta)
            self.by_slug[meta["slug"]] = meta

    def featured(self) -> list[dict]:
        return [item for item in self.items if item.get("featured")]


# --------------------------------------------------------------------------
# HTML 조각
# --------------------------------------------------------------------------
def nav_links(current: str, home: bool) -> str:
    items = [
        ("photos", "사진", "#photo" if home else "/photos/"),
        ("poems", "시", "#poem" if home else "/poems/"),
        ("essays", "에세이", "#essay" if home else "/essays/"),
        ("about", "소개", "#about" if home else "/about/"),
    ]
    out = []
    for key, label, href in items:
        active = ' aria-current="page"' if key == current else ""
        out.append(f'<a href="{href}"{active}>{label}</a>')
    if PRINT_ENABLED:
        print_href = "#print" if home else "/about/#print"
        out.append(f'<a class="nav__cta" href="{print_href}">프린트 문의</a>')
    return "\n".join(out)


def foot_links() -> str:
    items = [("사진", "/photos/"), ("시", "/poems/"), ("에세이", "/essays/"), ("소개", "/about/")]
    if PRINT_ENABLED:
        items.append(("프린트 문의", "/about/#print"))
    items.append(("RSS", "/feed.xml"))
    return "\n".join(f'        <a href="{href}">{label}</a>' for label, href in items)


def layout(
    *,
    title: str,
    description: str,
    body: str,
    current: str = "",
    path: str = "/",
    og_image: str = "",
    og_type: str = "website",
    home: bool = False,
    site: dict,
    extra_head: str = "",
    body_class: str = "",
) -> str:
    base = site["url"].rstrip("/")
    full_title = title if title == site["title"] else f"{title} — {site['title']}"
    image = og_image or (site.get("hero", {}) or {}).get("image", "")
    og_image_url = f"{base}{image}" if image.startswith("/") else image
    canonical = f"{base}{path}"
    og_image_tag = '<meta property="og:image" content="%s">' % attr(og_image_url) if og_image_url else ""
    twitter_card = "summary_large_image" if og_image_url else "summary"

    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(full_title)}</title>
<meta name="description" content="{attr(description)}">
<meta name="theme-color" content="#121213">
<link rel="canonical" href="{attr(canonical)}">
<meta property="og:type" content="{attr(og_type)}">
<meta property="og:site_name" content="{attr(site['title'])}">
<meta property="og:title" content="{attr(full_title)}">
<meta property="og:description" content="{attr(description)}">
<meta property="og:url" content="{attr(canonical)}">
{og_image_tag}
<meta name="twitter:card" content="{twitter_card}">
<link rel="alternate" type="application/rss+xml" title="{attr(site['title'])}" href="/feed.xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Serif+KR:wght@300;400;500;600&family=Noto+Sans+KR:wght@300;400;500;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/css/style.css">
{extra_head}</head>
<body class="{attr(body_class)}">
<a class="skip" href="#main">본문으로 바로가기</a>

<header class="topbar">
  <div class="wrap topbar__inner">
    <a class="brand" href="/" aria-label="{attr(site['title'])} 홈">
      <span class="brand__mark">{e(site['title'])}</span>
      <span class="brand__sub">{e(site.get('tagline', ''))}</span>
    </a>

    <nav class="nav" aria-label="주요 메뉴">
{nav_links(current, home)}
    </nav>

    <details class="mnav">
      <summary aria-label="메뉴 열기"><span class="bars"><i></i><i></i></span>메뉴</summary>
      <nav class="mnav__panel" aria-label="모바일 메뉴">
{nav_links(current, home)}
      </nav>
    </details>
  </div>
</header>

<main id="main">
{body}
</main>

<footer class="foot">
  <div class="wrap">
    <div class="foot__top">
      <div>
        <div class="foot__brand">{e(site['title'])}</div>
        <p class="foot__tag">{e(site.get('tagline', ''))}</p>
      </div>
      <nav class="foot__nav" aria-label="바닥 메뉴">
{foot_links()}
      </nav>
    </div>
    <div class="foot__bottom">
      <p class="foot__note">{e(site.get('footer_note', ''))}</p>
      <p>© {datetime.now().year} {e(site.get('title', '').upper())}</p>
    </div>
  </div>
</footer>

<script src="/js/main.js" defer></script>
</body>
</html>
"""


def photo_card(photo: dict, index: int, total: int, site_name: str) -> str:
    width = f' width="{photo["_w"]}"' if photo.get("_w") else ""
    height = f' height="{photo["_h"]}"' if photo.get("_h") else ""
    meta_bits = [b for b in (photo.get("location"), photo.get("film") or photo.get("camera"), photo.get("year")) if b]
    badge = "인화 가능" if (PRINT_ENABLED and photo.get("print_available")) else ""
    return f"""<figure class="shot">
  <a class="shot__frame" href="{attr(photo['url'])}" aria-label="{attr(photo['title'])} — 크게 보기">
    <span class="shot__badge">NO. {photo['no']:02d}</span>
    <img src="{attr(photo.get('image'))}" alt="{attr(photo.get('alt') or photo['title'])}"{width}{height} loading="lazy" decoding="async">
    <span class="shot__cta"><span>작품 보기</span></span>
  </a>
  <figcaption class="shot__cap">
    <div>
      <div class="shot__title">{e(photo['title'])}</div>
      <div class="shot__meta">{e(' · '.join(str(b) for b in meta_bits))}{' · <b class="shot__print">' + badge + '</b>' if badge else ''}</div>
    </div>
    <span class="shot__no">{photo['no']:02d} / {total:02d}</span>
  </figcaption>
</figure>"""


def essay_row(essay: dict) -> str:
    return f"""<article class="essay">
  <p class="essay__no">{essay['no']:02d}</p>
  <div>
    <h3><a href="{attr(essay['url'])}">{e(essay['title'])}<span class="essay__arrow" aria-hidden="true">→</span></a></h3>
    <p class="essay__ex">{e(essay.get('summary') or excerpt(essay['_body'], 120))}</p>
  </div>
  <p class="essay__date">{korean_date(essay.get('date'))}</p>
</article>"""


def poem_preview(body: str, max_lines: int = 3) -> str:
    stanzas = [s for s in re.split(r"\n\s*\n", (body or "").strip()) if s.strip()]
    if not stanzas:
        return ""
    lines = [line.strip() for line in stanzas[0].split("\n") if line.strip()][:max_lines]
    text = "<br>".join(inline_md(line) for line in lines)
    if len(stanzas) > 1 or len([l for l in stanzas[0].split("\n") if l.strip()]) > max_lines:
        text += ' <span class="poemrow__more">…</span>'
    return text


def poem_row(poem: dict) -> str:
    first = poem_preview(poem["_body"])
    return f"""<article class="poemrow">
  <a href="{attr(poem['url'])}">
    <div class="poemrow__head">
      <h3>{e(poem['title'])}</h3>
      <span class="poemrow__date">{korean_date(poem.get('date'))}</span>
    </div>
    <p class="poemrow__line">{first}</p>
  </a>
</article>"""


def print_form(site: dict, *, work: str = "", form_id: str = "print") -> str:
    contact = site.get("contact", {}) or {}
    endpoint = (contact.get("form_endpoint") or "").strip()
    access_key = (contact.get("form_access_key") or "").strip()
    email = (contact.get("email") or "").strip()
    action = endpoint or "#print"
    method = "post" if endpoint else "get"
    hidden = f'\n      <input type="hidden" name="access_key" value="{attr(access_key)}">' if endpoint and access_key else ""
    hidden += f'\n      <input type="hidden" name="_subject" value="binnamoo 프린트 문의">' if endpoint else ""
    mail_note = ""
    if not endpoint and email:
        mail_note = (
            f'<p class="print__note">문의는 <a href="mailto:{attr(email)}">{e(email)}</a> 로도 받습니다. '
            "보내기 버튼을 누르면 메일 앱이 열립니다.</p>"
        )
    else:
        mail_note = '<p class="print__note">보내주신 문의는 확인하는 대로 회신드립니다.</p>'
    return f"""<form class="form" id="{attr(form_id)}-form" action="{attr(action)}" method="{method}"
      data-endpoint="{attr(endpoint)}" data-email="{attr(email)}">
      {hidden.strip()}
      <label>
        <span>이름</span>
        <input type="text" name="name" placeholder="성함" autocomplete="name" required>
      </label>
      <label>
        <span>이메일</span>
        <input type="email" name="email" placeholder="회신받으실 주소" autocomplete="email" required>
      </label>
      <label class="full">
        <span>관심 작품</span>
        <input type="text" name="work" placeholder="예: 겨울 항구" value="{attr(work)}">
      </label>
      <label class="full">
        <span>문의 내용</span>
        <textarea name="message" placeholder="원하시는 사이즈와 수량, 궁금하신 점을 적어 주세요." required></textarea>
      </label>
      <button class="btn btn--ivory" type="submit">문의 보내기 <span class="arrow" aria-hidden="true">→</span></button>
    </form>
    {mail_note}"""


def print_card(site: dict, *, work: str = "", form_id: str = "print") -> str:
    data = site.get("print", {}) or {}
    steps = data.get("steps") or ["작품 선택", "사이즈 · 수량 상담", "견적 · 제작 안내"]
    step_html = "".join(
        f'<li><b>STEP {i + 1:02d}</b>{e(step)}</li>' for i, step in enumerate(steps[:3])
    )
    return f"""<div class="print" id="print">
  <p class="print__label">PRINT INQUIRY</p>
  <h2 class="print__title">{e(data.get('heading', '작품 인화 문의'))}</h2>
  <p class="print__desc">{e(data.get('desc', ''))}</p>
  <ol class="print__steps">
    {step_html}
  </ol>
{print_form(site, work=work, form_id=form_id)}
</div>"""


def archive_card(photos: Collection, poems: Collection, essays: Collection) -> str:
    """프린트 문의 자리에 놓는 조용한 안내 카드 (프린트 메뉴를 쉬는 동안)."""
    rows = [
        ("사진", "/photos/", len(photos.items)),
        ("시", "/poems/", len(poems.items)),
        ("에세이", "/essays/", len(essays.items)),
    ]
    items = "".join(
        f'<li><a href="{href}"><span>{e(label)}</span>'
        f'<span class="archive__num">{count:02d}</span></a></li>'
        for label, href, count in rows
    )
    return f"""<aside class="archive" aria-label="아카이브 안내">
  <p class="archive__label">ARCHIVE</p>
  <p class="archive__lead">사진과 시, 에세이를 한곳에 모아 두었습니다. 서두르지 않고, 오래 두고 보고 싶은 것들만 천천히 쌓아 갑니다.</p>
  <ul class="archive__list">
    {items}
  </ul>
</aside>"""


def side_card(site: dict, photos: Collection, poems: Collection, essays: Collection) -> str:
    """소개 옆 칸. 프린트 문의를 켜면 문의 카드, 끄면 조용한 아카이브 안내 카드."""
    if PRINT_ENABLED:
        return print_card(site)
    return archive_card(photos, poems, essays)


def pager(items: list[dict], index: int, label: str) -> str:
    prev_item = items[index - 1] if index > 0 else None
    next_item = items[index + 1] if index + 1 < len(items) else None
    if not prev_item and not next_item:
        return ""
    left = (
        f'<a class="pager__link pager__link--prev" href="{attr(prev_item["url"])}">'
        f'<span class="pager__dir">← 이전 {label}</span>'
        f'<span class="pager__title">{e(prev_item["title"])}</span></a>'
        if prev_item
        else "<span></span>"
    )
    right = (
        f'<a class="pager__link pager__link--next" href="{attr(next_item["url"])}">'
        f'<span class="pager__dir">다음 {label} →</span>'
        f'<span class="pager__title">{e(next_item["title"])}</span></a>'
        if next_item
        else "<span></span>"
    )
    return f'<nav class="pager" aria-label="이전 · 다음 글">{left}{right}</nav>'


# --------------------------------------------------------------------------
# 페이지 만들기
# --------------------------------------------------------------------------
def build_home(site: dict, photos: Collection, poems: Collection, essays: Collection) -> str:
    featured = photos.featured()
    pool = featured if featured else photos.items
    chosen: list[dict] = []
    for photo in photos.items:
        if photo in pool:
            chosen.append(photo)
        if len(chosen) >= 6:
            break
    if not chosen:
        chosen = photos.items[:6]

    lead_poem = (poems.featured() or poems.items or [None])[0]
    latest_essays = essays.items[:3]
    hero = site.get("hero", {}) or {}
    about = site.get("about", {}) or {}

    hero_size = image_size(str(hero.get("image", "")))
    hero_attrs = f' width="{hero_size[0]}" height="{hero_size[1]}"' if hero_size else ""

    poem_block = ""
    if lead_poem:
        poem_block = f"""  <section class="section poem-sec" id="poem">
    <div class="poem">
      <p class="label">02 / 시</p>
      <h2>{e(lead_poem['title'])}</h2>
      <div class="poem__rule" aria-hidden="true"></div>
      <blockquote>
{poem_to_html(lead_poem['_body'])}
      </blockquote>
      <p class="poem__sign">{korean_date(lead_poem.get('date'))}</p>
      <div class="poem__more">
        <a class="section__link" href="/poems/">시 더 보기 →</a>
      </div>
    </div>
  </section>"""

    facts = about.get("facts") or []
    facts_html = "".join(
        f"<div><dt>{e(f.get('label', ''))}</dt><dd>{e(f.get('value', ''))}</dd></div>"
        for f in facts
        if isinstance(f, dict)
    )
    about_paragraphs = "".join(f"<p>{e(p)}</p>" for p in (about.get("paragraphs") or []))

    if PRINT_ENABLED:
        hero_second_btn = '<a class="btn btn--ghost" href="#print">프린트 문의</a>'
        ticker_bits = ["PHOTOGRAPHS", "시", "ESSAYS", "프린트 문의", "FILM · SILVER GELATIN · ARCHIVAL PRINT"]
    else:
        hero_second_btn = '<a class="btn btn--ghost" href="#about">소개 보기</a>'
        ticker_bits = ["PHOTOGRAPHS", "시", "ESSAYS", "FILM · SILVER GELATIN"]
    ticker_row = '      ' + '<span class="dot">●</span>\n      '.join(f"<span>{b}</span>" for b in ticker_bits)

    body = f"""  <section class="hero">
    <div class="hero__bg">
      <img src="{attr(hero.get('image', ''))}" alt="{attr(hero.get('alt', ''))}"{hero_attrs}>
    </div>
    <div class="wrap hero__inner">
      <p class="hero__kicker">{e(hero.get('kicker', 'PHOTOGRAPHS · POEMS · ESSAYS'))}</p>
      <h1>{e(hero.get('title', site['title']))}</h1>
      <p class="hero__lede">{e(hero.get('lede', '')).replace(chr(10), '<br>')}</p>
      <div class="hero__actions">
        <a class="btn btn--ivory" href="#photo">사진 보기 <span class="arrow" aria-hidden="true">→</span></a>
        {hero_second_btn}
      </div>
    </div>
    <p class="hero__mark">{e(site.get('title', '').upper())}.COM<br>ARCHIVE {datetime.now().year}</p>
  </section>

  <div class="ticker" aria-hidden="true">
    <div class="wrap ticker__row">
      {ticker_row}
    </div>
  </div>

  <section class="section section--surface" id="photo">
    <div class="wrap">
      <div class="section__head">
        <div>
          <span class="label">01 / 사진</span>
          <h2 class="section__title">최근의 사진</h2>
          <p class="section__desc">{e(site.get('photos_intro', '필름으로 담은 풍경과 사물들. 천천히, 오래 보고 싶은 장면들.'))}</p>
        </div>
        <a class="section__link" href="/photos/">사진 전체 보기 →</a>
      </div>

      <div class="wall">
{chr(10).join('        ' + photo_card(p, i, len(photos.items), site['title']) for i, p in enumerate(chosen)) or '        <p class="empty">아직 올린 사진이 없습니다.</p>'}
      </div>

      <div class="wall__foot">
        <a class="btn btn--ghost" href="/photos/">사진 더 보기</a>
      </div>
    </div>
  </section>

{poem_block}

  <section class="section" id="essay">
    <div class="wrap">
      <div class="section__head">
        <div>
          <span class="label">03 / 에세이</span>
          <h2 class="section__title">기록</h2>
          <p class="section__desc">{e(site.get('essays_intro', '사진을 찍으며 남긴 짧은 글들. 계절과 장소, 그리고 그날의 마음.'))}</p>
        </div>
        <a class="section__link" href="/essays/">에세이 전체 보기 →</a>
      </div>

      <div class="essays">
{chr(10).join('        ' + essay_row(x) for x in latest_essays) or '        <p class="empty">아직 올린 에세이가 없습니다.</p>'}
      </div>
    </div>
  </section>

  <section class="section section--surface" id="about">
    <div class="wrap">
      <div class="section__head">
        <div>
          <span class="label">04 / 소개</span>
          <h2 class="section__title">{e(about.get('heading', site['title']))}</h2>
        </div>
        <a class="section__link" href="/about/">소개 더 보기 →</a>
      </div>

      <div class="about">
        <div class="about__body">
{about_paragraphs}
          <p class="about__sign">{e(site['title'])}</p>

          <dl class="about__facts">
{facts_html}
          </dl>
        </div>

{side_card(site, photos, poems, essays)}
      </div>
    </div>
  </section>"""

    description = site.get("description") or f"{site['title']} — 사진, 시, 에세이를 모아 두는 개인 아카이브."
    return layout(
        title=site["title"],
        description=description,
        body=body,
        current="",
        path="/",
        site=site,
        home=True,
    )


def build_photos_index(site: dict, photos: Collection) -> str:
    cards = "\n".join(
        "        " + photo_card(p, i, len(photos.items), site["title"]) for i, p in enumerate(photos.items)
    )
    body = f"""  <section class="pagehead">
    <div class="wrap">
      <p class="label">PHOTOGRAPHS</p>
      <h1 class="pagehead__title">사진</h1>
      <p class="pagehead__desc">{e(site.get('photos_intro', '필름으로 담은 풍경과 사물들.'))} 작품을 누르면 크게 볼 수 있습니다.</p>
    </div>
  </section>

  <section class="section">
    <div class="wrap">
      <div class="wall wall--full">
{cards or '        <p class="empty">아직 올린 사진이 없습니다.</p>'}
      </div>
    </div>
  </section>"""
    return layout(
        title="사진",
        description=f"{site['title']} 사진 모음 — 필름으로 담은 풍경과 사물.",
        body=body,
        current="photos",
        path="/photos/",
        site=site,
    )


def build_photo_detail(site: dict, photos: Collection, index: int) -> str:
    photo = photos.items[index]
    width = f' width="{photo["_w"]}"' if photo.get("_w") else ""
    height = f' height="{photo["_h"]}"' if photo.get("_h") else ""
    meta_rows = [
        ("촬영지", photo.get("location")),
        ("카메라", photo.get("camera")),
        ("필름", photo.get("film")),
        ("연도", photo.get("year")),
    ]
    if PRINT_ENABLED:
        meta_rows.append(("인화", "가능 (지클레 프린트)" if photo.get("print_available") else "문의"))
    meta_html = "".join(
        f"<div><dt>{e(k)}</dt><dd>{e(v)}</dd></div>" for k, v in meta_rows if v
    )
    if not PRINT_ENABLED:
        print_link = ""
    elif photo.get("print_available"):
        print_link = (
            f'<a class="btn btn--ivory" href="/about/?work={attr(quote(photo["title"]))}#print">이 작품 프린트 문의 '
            f'<span class="arrow" aria-hidden="true">→</span></a>'
        )
    else:
        print_link = '<a class="btn btn--ghost" href="/about/#print">프린트 문의</a>'
    actions_html = f'\n          <div class="detail__actions">{print_link}</div>' if print_link else ""

    body = f"""  <section class="detail">
    <div class="wrap">
      <nav class="crumb" aria-label="위치">
        <a href="/photos/">사진</a>
        <span aria-hidden="true">/</span>
        <span>{e(photo['title'])}</span>
      </nav>

      <figure class="detail__figure">
        <img src="{attr(photo.get('image'))}" alt="{attr(photo.get('alt') or photo['title'])}"{width}{height}>
      </figure>

      <div class="detail__grid">
        <div class="detail__main">
          <p class="label">NO. {photo['no']:02d} / {len(photos.items):02d}</p>
          <h1 class="detail__title">{e(photo['title'])}</h1>
          <p class="detail__desc">{e(photo.get('description', ''))}</p>
        </div>

        <aside class="detail__aside">
          <dl class="detail__meta">
{meta_html}
          </dl>{actions_html}
        </aside>
      </div>

      {pager(photos.items, index, '사진')}
    </div>
  </section>"""

    return layout(
        title=photo["title"],
        description=plain(photo.get("description") or photo.get("alt") or photo["title"], 160),
        body=body,
        current="photos",
        path=photo["url"],
        og_image=str(photo.get("image") or ""),
        og_type="article",
        site=site,
    )


def build_poems_index(site: dict, poems: Collection) -> str:
    rows = "\n".join("      " + poem_row(p) for p in poems.items)
    body = f"""  <section class="pagehead">
    <div class="wrap">
      <p class="label">POEMS</p>
      <h1 class="pagehead__title">시</h1>
      <p class="pagehead__desc">사진을 찍던 마음으로 남긴 짧은 시들.</p>
    </div>
  </section>

  <section class="section">
    <div class="wrap wrap--narrow">
      <div class="poemlist">
{rows or '        <p class="empty">아직 올린 시가 없습니다.</p>'}
      </div>
    </div>
  </section>"""
    return layout(
        title="시",
        description=f"{site['title']} 시 모음.",
        body=body,
        current="poems",
        path="/poems/",
        site=site,
    )


def build_poem_detail(site: dict, poems: Collection, index: int) -> str:
    poem = poems.items[index]
    body = f"""  <article class="reader reader--poem">
    <div class="reader__inner">
      <nav class="crumb" aria-label="위치">
        <a href="/poems/">시</a>
        <span aria-hidden="true">/</span>
        <span>{e(poem['title'])}</span>
      </nav>
      <p class="label">POEM</p>
      <h1 class="reader__title">{e(poem['title'])}</h1>
      <p class="reader__date">{korean_date(poem.get('date'))}</p>
      <div class="poem__rule" aria-hidden="true"></div>
      <blockquote class="reader__poem">
{poem_to_html(poem['_body'])}
      </blockquote>
      <p class="poem__sign">{e(site['title'])}</p>
      {pager(poems.items, index, '시')}
    </div>
  </article>"""
    return layout(
        title=poem["title"],
        description=excerpt(poem["_body"], 150),
        body=body,
        current="poems",
        path=poem["url"],
        og_type="article",
        site=site,
        body_class="page-reader",
    )


def build_essays_index(site: dict, essays: Collection) -> str:
    rows = "\n".join("        " + essay_row(x) for x in essays.items)
    body = f"""  <section class="pagehead">
    <div class="wrap">
      <p class="label">ESSAYS</p>
      <h1 class="pagehead__title">에세이</h1>
      <p class="pagehead__desc">{e(site.get('essays_intro', '사진을 찍으며 남긴 짧은 글들.'))}</p>
    </div>
  </section>

  <section class="section">
    <div class="wrap">
      <div class="essays">
{rows or '        <p class="empty">아직 올린 에세이가 없습니다.</p>'}
      </div>
    </div>
  </section>"""
    return layout(
        title="에세이",
        description=f"{site['title']} 에세이 모음.",
        body=body,
        current="essays",
        path="/essays/",
        site=site,
    )


def build_essay_detail(site: dict, essays: Collection, index: int) -> str:
    essay = essays.items[index]
    summary = essay.get("summary") or ""
    summary_html = f'<p class="reader__summary">{e(summary)}</p>' if summary else ""
    body = f"""  <article class="reader">
    <div class="reader__inner">
      <nav class="crumb" aria-label="위치">
        <a href="/essays/">에세이</a>
        <span aria-hidden="true">/</span>
        <span>{e(essay['title'])}</span>
      </nav>
      <p class="label">ESSAY</p>
      <h1 class="reader__title">{e(essay['title'])}</h1>
      <p class="reader__date">{korean_date(essay.get('date'))}</p>
      {summary_html}
      <div class="prose">
{md_to_html(essay['_body'])}
      </div>
      <p class="poem__sign">{e(site['title'])}</p>
      {pager(essays.items, index, '글')}
    </div>
  </article>"""
    return layout(
        title=essay["title"],
        description=plain(summary or excerpt(essay["_body"], 160), 160),
        body=body,
        current="essays",
        path=essay["url"],
        og_type="article",
        site=site,
        body_class="page-reader",
    )


def build_about(site: dict, photos: Collection, poems: Collection, essays: Collection) -> str:
    about = site.get("about", {}) or {}
    paragraphs = "".join(f"<p>{e(p)}</p>" for p in (about.get("paragraphs") or []))
    facts = about.get("facts") or []
    facts_html = "".join(
        f"<div><dt>{e(f.get('label', ''))}</dt><dd>{e(f.get('value', ''))}</dd></div>"
        for f in facts
        if isinstance(f, dict)
    )
    body = f"""  <section class="pagehead">
    <div class="wrap">
      <p class="label">ABOUT</p>
      <h1 class="pagehead__title">{e(about.get('heading', site['title']))}</h1>
      <p class="pagehead__desc">{e(about.get('intro', ''))}</p>
    </div>
  </section>

  <section class="section">
    <div class="wrap">
      <div class="about about--page">
        <div class="about__body">
{paragraphs}
          <p class="about__sign">{e(site['title'])}</p>

          <dl class="about__facts">
{facts_html}
          </dl>
        </div>

{side_card(site, photos, poems, essays)}
      </div>
    </div>
  </section>"""
    return layout(
        title="소개",
        description=plain(about.get("intro") or (about.get("paragraphs") or [""])[0], 160),
        body=body,
        current="about",
        path="/about/",
        site=site,
    )


def build_404(site: dict) -> str:
    body = """  <section class="pagehead pagehead--center">
    <div class="wrap">
      <p class="label">404</p>
      <h1 class="pagehead__title">페이지를 찾을 수 없습니다</h1>
      <p class="pagehead__desc">주소가 바뀌었거나 지워진 페이지입니다. 아래에서 다시 찾아가실 수 있습니다.</p>
      <div class="hero__actions hero__actions--center">
        <a class="btn btn--ivory" href="/">처음으로</a>
        <a class="btn btn--ghost" href="/photos/">사진 보기</a>
      </div>
    </div>
  </section>"""
    return layout(
        title="페이지를 찾을 수 없습니다",
        description="요청하신 페이지를 찾을 수 없습니다.",
        body=body,
        path="/404.html",
        site=site,
    )


def build_feed(site: dict, poems: Collection, essays: Collection) -> str:
    base = site["url"].rstrip("/")
    entries: list[tuple[dict, str]] = [(x, "에세이") for x in essays.items] + [(x, "시") for x in poems.items]
    entries.sort(key=lambda pair: (pair[0]["_date"] or datetime(1900, 1, 1)), reverse=True)

    items = []
    for entry, kind in entries[:30]:
        link = base + entry["url"]
        published = entry["_date"].strftime("%a, %d %b %Y 00:00:00 +0900") if entry["_date"] else ""
        summary = entry.get("summary") or excerpt(entry["_body"], 200)
        items.append(
            f"""    <item>
      <title>{e(entry['title'])}</title>
      <link>{e(link)}</link>
      <guid isPermaLink="true">{e(link)}</guid>
      <category>{e(kind)}</category>
      <pubDate>{published}</pubDate>
      <description>{e(summary)}</description>
    </item>"""
        )
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>{e(site['title'])}</title>
    <link>{e(base)}/</link>
    <description>{e(site.get('description', ''))}</description>
    <language>ko</language>
    <lastBuildDate>{datetime.now().strftime('%a, %d %b %Y %H:%M:%S +0900')}</lastBuildDate>
{chr(10).join(items)}
  </channel>
</rss>
"""


def build_sitemap(site: dict, photos: Collection, poems: Collection, essays: Collection) -> str:
    base = site["url"].rstrip("/")
    urls = [("/", "1.0"), ("/photos/", "0.9"), ("/poems/", "0.8"), ("/essays/", "0.8"), ("/about/", "0.6")]
    for item in photos.items:
        urls.append((item["url"], "0.7"))
    for item in poems.items:
        urls.append((item["url"], "0.6"))
    for item in essays.items:
        urls.append((item["url"], "0.6"))

    body = []
    for path, priority in urls:
        body.append(
            f"  <url><loc>{e(base + path)}</loc>"
            f"<changefreq>{'weekly' if path.count('/') < 2 else 'yearly'}</changefreq>"
            f"<priority>{priority}</priority></url>"
        )
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{chr(10).join(body)}
</urlset>
"""


# --------------------------------------------------------------------------
# 실행
# --------------------------------------------------------------------------
def write(rel_path: str, text: str) -> None:
    target = DIST / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def copy_static() -> None:
    if not STATIC.exists():
        return
    for item in sorted(STATIC.rglob("*")):
        rel = item.relative_to(STATIC)
        target = DIST / rel
        if item.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(item, target)


def main() -> int:
    site_path = CONTENT / "site.json"
    if not site_path.exists():
        print("content/site.json 이 없습니다.", file=sys.stderr)
        return 1
    site = json.loads(site_path.read_text(encoding="utf-8"))

    photos = Collection("photos", "photos", "사진")
    poems = Collection("poems", "poems", "시")
    essays = Collection("essays", "essays", "에세이")
    for collection in (photos, poems, essays):
        collection.load()

    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True, exist_ok=True)
    copy_static()

    write("index.html", build_home(site, photos, poems, essays))
    write("photos/index.html", build_photos_index(site, photos))
    for i in range(len(photos.items)):
        write(f"photos/{photos.items[i]['slug']}/index.html", build_photo_detail(site, photos, i))
    write("poems/index.html", build_poems_index(site, poems))
    for i in range(len(poems.items)):
        write(f"poems/{poems.items[i]['slug']}/index.html", build_poem_detail(site, poems, i))
    write("essays/index.html", build_essays_index(site, essays))
    for i in range(len(essays.items)):
        write(f"essays/{essays.items[i]['slug']}/index.html", build_essay_detail(site, essays, i))
    write("about/index.html", build_about(site, photos, poems, essays))
    write("404.html", build_404(site))
    write("feed.xml", build_feed(site, poems, essays))
    write("sitemap.xml", build_sitemap(site, photos, poems, essays))
    write(
        "robots.txt",
        f"User-agent: *\nAllow: /\nDisallow: /admin/\n\nSitemap: {site['url'].rstrip('/')}/sitemap.xml\n",
    )

    pages = sum(1 for _ in DIST.rglob("*.html"))
    print(f"빌드 완료 · 사진 {len(photos.items)} · 시 {len(poems.items)} · 에세이 {len(essays.items)} · HTML {pages}개 → dist/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
