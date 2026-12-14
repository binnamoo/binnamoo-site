#!/usr/bin/env python3
"""
binnamoo.com — 빌드 결과 점검 (개발용, 표준 라이브러리만 사용)

    python3 build.py && python3 tools/verify.py

dist/ 를 잠시 HTTP 서버로 띄우고 모든 페이지와 그 안의 CSS·JS·사진 주소를
실제로 요청해 200 으로 응답하는지 확인합니다. (배포에는 필요 없음)
"""

from __future__ import annotations

import functools
import http.server
import re
import socketserver
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
PORT = 8123
BASE = f"http://127.0.0.1:{PORT}"

LINK_RE = re.compile(r'(?:href|src)="([^"]+)"')


def serve() -> socketserver.TCPServer:
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):  # 점검 중에는 로그를 남기지 않습니다
            pass

    class Server(socketserver.TCPServer):
        allow_reuse_address = True

    handler = functools.partial(Quiet, directory=str(DIST))
    server = Server(("127.0.0.1", PORT), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def get(path: str) -> int:
    url = BASE + path
    try:
        with urllib.request.urlopen(url, timeout=10) as res:
            return res.status
    except urllib.error.HTTPError as exc:
        return exc.code
    except Exception:
        return 0


def collect_pages() -> list[str]:
    pages = []
    for path in sorted(DIST.rglob("*.html")):
        rel = path.relative_to(DIST).as_posix()
        if rel.startswith("admin/"):
            continue
        pages.append("/" if rel == "index.html" else "/" + rel)
    return pages


def run() -> int:
    if not DIST.exists():
        print("dist/ 가 없습니다. 먼저 python3 build.py 를 실행하세요.", file=sys.stderr)
        return 1

    server = serve()
    problems: list[str] = []
    checked_assets: dict[str, int] = {}

    try:
        pages = collect_pages()
        for page in pages:
            status = get(page)
            if status != 200:
                problems.append(f"{page} → HTTP {status}")
                continue
            rel = "index.html" if page == "/" else page.lstrip("/")
            text = (DIST / rel).read_text(encoding="utf-8")
            if "<title>" not in text:
                problems.append(f"{page} → <title> 없음")
            for link in sorted(set(LINK_RE.findall(text))):
                if link.startswith(("http://", "https://", "mailto:", "tel:", "javascript:", "data:", "#")):
                    continue
                target = link.split("#")[0].split("?")[0]
                if not target:
                    continue
                if target.startswith("/"):
                    url = target
                else:
                    base_dir = "/" if page == "/" else "/" + rel.rsplit("/", 1)[0] + "/" if "/" in rel else "/"
                    url = base_dir + target
                url = url.replace("//", "/")
                if url not in checked_assets:
                    status = get(url)
                    # 확장자 없는 주소(/poem)는 배포 환경에서 /poem.html 로 서비스됩니다.
                    if status == 404 and "." not in url.rsplit("/", 1)[-1]:
                        status = get(url + ".html")
                    checked_assets[url] = status
                if checked_assets[url] != 200:
                    problems.append(f"{page} → {link} (HTTP {checked_assets[url]})")

        # 관리 화면·헤더·안내 파일
        for path in ("/admin/", "/admin/index.html", "/admin/config.yml", "/_headers", "/_redirects", "/robots.txt", "/sitemap.xml", "/404.html", "/assets/style.css", "/assets/site.js"):
            status = get(path)
            if status != 200:
                problems.append(f"{path} → HTTP {status}")
    finally:
        server.shutdown()

    print(f"점검 페이지 {len(pages)}개 · 내부 자원 {len(checked_assets)}개")
    print(" - " + "\n - ".join(pages))
    if problems:
        print(f"\n문제 {len(problems)}건:")
        for line in problems:
            print(" -", line)
        return 1
    print("문제 없음: 모든 페이지 200, 내부 CSS·JS·링크 200, /admin/ 보존 확인")
    return 0


if __name__ == "__main__":
    sys.exit(run())
