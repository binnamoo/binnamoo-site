#!/usr/bin/env python3
"""
binnamoo.com — 배포용 빌드 스크립트

    python3 build.py

1) darkroom/  암실 블랙 버전의 정적 페이지(HTML · CSS · JS)를 dist/ 로 복사
2) static/    관리 화면(/admin/, Sveltia CMS) · 사진(/uploads/) · _headers 를 dist/ 로 복사
3) 옛 주소 안내(_redirects) · robots.txt · sitemap.xml 을 만들어 dist/ 에 둡니다

Cloudflare Pages 가 이 스크립트를 실행하고 dist/ 를 배포합니다.
  Build command          python3 build.py
  Build output directory dist
표준 라이브러리만 사용합니다 — 설치할 것이 없습니다.
"""

from __future__ import annotations

import posixpath
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DARKROOM = ROOT / "darkroom"
STATIC = ROOT / "static"
DIST = ROOT / "dist"

SITE_URL = "https://binnamoo.com"

# 옛 사이트(밝은 B안, /photos/ · /poems/ · /essays/ · /about/) 주소 → 암실 블랙 버전 주소
REDIRECTS = [
    ("/photos/*", "/gallery"),
    ("/poems/*", "/poem"),
    ("/essays/*", "/essay"),
    ("/about/*", "/beoh"),
    ("/feed.xml", "/"),
]

# 사이트맵 우선순위 (적지 않은 주소는 0.6)
PRIORITY = {
    "/": "1.0",
    "/gallery": "0.9",
    "/travel": "0.8",
    "/poem": "0.8",
    "/essay": "0.8",
    "/beoh": "0.7",
}

SKIP_NAMES = {".DS_Store", ".gitkeep", "Thumbs.db"}
EXTERNAL = ("http://", "https://", "//", "mailto:", "tel:", "javascript:", "data:", "#")
LINK_RE = re.compile(r'(?:href|src)="([^"]+)"')


# --------------------------------------------------------------------------
# 복사
# --------------------------------------------------------------------------
def copy_tree(src: Path, dest: Path) -> list[Path]:
    copied: list[Path] = []
    if not src.exists():
        return copied
    for item in sorted(src.rglob("*")):
        if item.name in SKIP_NAMES:
            continue
        rel = item.relative_to(src)
        target = dest / rel
        if item.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(item, target)
        copied.append(rel)
    return copied


# --------------------------------------------------------------------------
# 덧붙이는 파일들
# --------------------------------------------------------------------------
def write_redirects() -> None:
    lines = ["# 옛 주소를 암실 블랙 버전의 새 주소로 넘깁니다 (Cloudflare Pages)"]
    for old, new in REDIRECTS:
        lines.append(f"{old:<12} {new:<18} 301")
    (DIST / "_redirects").write_text("\n".join(lines) + "\n", encoding="utf-8")


def clean_url(rel: str) -> str:
    """dist 안의 파일 경로 → Cloudflare Pages 가 실제로 서비스하는 주소.

    Cloudflare Pages 는 /poem.html 로 들어오면 /poem 으로 308 이동시키므로,
    사이트맵·안내 주소는 확장자 없는 쪽을 씁니다.
    """
    if rel == "index.html":
        return "/"
    if rel.endswith(".html"):
        return "/" + rel[: -len(".html")]
    return "/" + rel


def page_urls() -> list[str]:
    urls = []
    for path in sorted(DIST.rglob("*.html")):
        rel = path.relative_to(DIST).as_posix()
        if rel.startswith("admin/") or rel == "404.html":
            continue
        urls.append(clean_url(rel))
    return urls


def write_sitemap() -> None:
    rows = []
    for url in page_urls():
        rows.append(
            f"  <url><loc>{SITE_URL}{url}</loc>"
            f"<changefreq>{'weekly' if url == '/' else 'monthly'}</changefreq>"
            f"<priority>{PRIORITY.get(url, '0.6')}</priority></url>"
        )
    text = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(rows)
        + "\n</urlset>\n"
    )
    (DIST / "sitemap.xml").write_text(text, encoding="utf-8")


def write_robots() -> None:
    text = (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /admin/\n"
        "\n"
        f"Sitemap: {SITE_URL}/sitemap.xml\n"
    )
    (DIST / "robots.txt").write_text(text, encoding="utf-8")


# --------------------------------------------------------------------------
# 점검 — dist/ 안의 내부 링크가 모두 실제 파일을 가리키는지
# --------------------------------------------------------------------------
def resolve(page_rel: str, link: str) -> str | None:
    """HTML 안의 링크를 dist/ 기준 상대 경로로 바꿉니다. 검사할 필요가 없으면 None."""
    if not link or link.startswith(EXTERNAL):
        return None
    clean = link.split("#")[0].split("?")[0]
    if not clean:
        return None
    if clean.startswith("/"):
        rel = clean.lstrip("/")
    else:
        rel = posixpath.normpath(posixpath.join(posixpath.dirname(page_rel), clean))
    if rel.startswith(".."):
        return None
    return rel


def existing_target(rel: str) -> bool:
    if rel in ("", "."):
        return (DIST / "index.html").exists()
    target = DIST / rel
    if target.is_file():
        return True
    # 확장자 없는 주소(/poem)는 /poem.html 파일로 서비스됩니다.
    # (/gallery 처럼 폴더와 파일 이름이 겹치는 경우가 있어 파일을 먼저 봅니다.)
    if (DIST / f"{rel}.html").is_file():
        return True
    if target.is_dir():
        return (target / "index.html").exists()
    return False


def check_links() -> list[str]:
    problems: list[str] = []
    for path in sorted(DIST.rglob("*.html")):
        rel = path.relative_to(DIST).as_posix()
        text = path.read_text(encoding="utf-8")
        for link in sorted(set(LINK_RE.findall(text))):
            target = resolve(rel, link)
            if target is None:
                continue
            if not existing_target(target):
                problems.append(f"{rel} → {link}")
    return problems


# --------------------------------------------------------------------------
# 실행
# --------------------------------------------------------------------------
def main() -> int:
    if not (DARKROOM / "index.html").exists():
        print("darkroom/index.html 이 없습니다.", file=sys.stderr)
        return 1
    if not (STATIC / "admin" / "index.html").exists():
        print("static/admin/index.html(관리 화면)이 없습니다.", file=sys.stderr)
        return 1

    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)

    copy_tree(DARKROOM, DIST)
    assets = copy_tree(STATIC, DIST)

    write_redirects()
    write_sitemap()
    write_robots()

    problems = check_links()

    html_count = sum(1 for _ in DIST.rglob("*.html"))
    print(
        f"빌드 완료 · 암실 블랙 버전 HTML {html_count}개 · static {len(assets)}개 파일 "
        f"(/admin/ 포함) → dist/"
    )
    if problems:
        print(f"\n깨진 내부 링크 {len(problems)}건:", file=sys.stderr)
        for line in problems:
            print(" -", line, file=sys.stderr)
        return 1
    print("내부 링크 점검: 깨진 링크 없음")
    return 0


if __name__ == "__main__":
    sys.exit(main())
