#!/usr/bin/env python3
"""
binnamoo.com — 빌드 결과 점검 (개발용)

    python3 tools/verify.py

dist/ 를 임시 HTTP 서버로 띄우고 Chromium(1280px · 390px)으로 모든 페이지를 열어
콘솔 오류, 깨진 이미지·링크, 가로 넘침을 확인하고 screenshots/ 에 화면을 저장합니다.
Playwright 가 설치된 환경에서만 동작합니다 (사이트 배포에는 필요 없음).
"""

from __future__ import annotations

import functools
import http.server
import socketserver
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
SHOTS = ROOT / "screenshots"
PORT = 8123
BASE = f"http://127.0.0.1:{PORT}"

def serve() -> socketserver.TCPServer:
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(DIST))

    class Quiet(socketserver.TCPServer):
        allow_reuse_address = True

    server = Quiet(("127.0.0.1", PORT), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


class Recorder:
    def __init__(self, page):
        self.console: list[str] = []
        self.errors: list[str] = []
        self.failed: list[str] = []
        page.on("console", self._console)
        page.on("pageerror", lambda exc: self.errors.append(f"pageerror: {exc}"))
        page.on("requestfailed", lambda req: self.failed.append(f"{req.url} ({req.failure})"))
        page.on("response", self._response)

    def _console(self, msg):
        if msg.type in ("error", "warning"):
            text = msg.text
            if "favicon" in text:
                return
            self.console.append(f"console.{msg.type}: {text}")

    def _response(self, response):
        if response.status >= 400 and not response.url.endswith("favicon.ico"):
            self.failed.append(f"HTTP {response.status} {response.url}")

    def report(self) -> list[str]:
        return self.console + self.errors + self.failed


def collect_pages() -> list[str]:
    pages = ["/"]
    for path in sorted(DIST.rglob("index.html")):
        rel_dir = path.parent.relative_to(DIST).as_posix()
        if rel_dir.startswith("admin"):
            continue
        if rel_dir == ".":
            continue
        pages.append(f"/{rel_dir}/")
    if (DIST / "404.html").exists():
        pages.append("/404.html")
    # 중복 제거, 순서 보존
    seen, out = set(), []
    for p in pages:
        if p not in seen:
            seen.add(p)
            out.append(p)
    return out


def run() -> int:
    server = serve()
    problems: list[str] = []
    SHOTS.mkdir(exist_ok=True)
    pages = collect_pages()

    with sync_playwright() as p:
        browser = p.chromium.launch()
        for label, width, height in (("desktop", 1280, 900), ("mobile", 390, 844)):
            context = browser.new_context(
                viewport={"width": width, "height": height},
                device_scale_factor=2 if label == "mobile" else 1,
                is_mobile=label == "mobile",
                has_touch=label == "mobile",
                locale="ko-KR",
            )
            page = context.new_page()
            for path in pages:
                rec = Recorder(page)
                response = page.goto(BASE + path, wait_until="networkidle")
                page.wait_for_timeout(250)

                if response is None or response.status >= 400:
                    problems.append(f"[{label}] {path} 응답 {response.status if response else '없음'}")

                # 콘솔·네트워크 오류
                for line in rec.report():
                    problems.append(f"[{label}] {path} {line}")

                # 제목
                if not page.title():
                    problems.append(f"[{label}] {path} <title> 없음")

                # 이미지 깨짐
                broken = page.evaluate(
                    "() => Array.from(document.images).filter(i => !i.complete || i.naturalWidth === 0).map(i => i.currentSrc || i.src)"
                )
                for src in broken:
                    problems.append(f"[{label}] {path} 이미지 깨짐: {src}")

                # 가로 넘침
                overflow = page.evaluate(
                    "() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth})"
                )
                if overflow["sw"] > overflow["iw"] + 1:
                    problems.append(f"[{label}] {path} 가로 넘침 {overflow['sw']} > {overflow['iw']}")

                # 내부 링크 (수집만; 응답은 아래에서 일괄 확인)
                page.evaluate("() => window.scrollTo(0, document.body.scrollHeight)")
                page.wait_for_timeout(120)
                page.evaluate("() => window.scrollTo(0, 0)")

                if label == "desktop" and path in ("/", "/photos/", "/about/", "/essays/pilreum-han-roleul-machigo/"):
                    name = "home" if path == "/" else path.strip("/").replace("/", "-")
                    page.screenshot(path=str(SHOTS / f"{name}-desktop.png"), full_page=True)
                if label == "mobile" and path in ("/", "/photos/"):
                    name = "home" if path == "/" else path.strip("/").replace("/", "-")
                    page.screenshot(path=str(SHOTS / f"{name}-mobile.png"), full_page=True)
            context.close()

        # 모든 페이지의 내부 링크를 모아 200 확인
        check_context = browser.new_context()
        req = check_context.request
        link_targets: set[str] = set()
        for path in pages:
            html = (DIST / path.strip("/") / "index.html") if path != "/" else (DIST / "index.html")
            if path == "/404.html":
                html = DIST / "404.html"
            if not html.exists():
                continue
            text = html.read_text(encoding="utf-8")
            import re

            for href in re.findall(r'href="([^"]+)"', text):
                if href.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                link_targets.add(href)

        for href in sorted(link_targets):
            target = BASE + href.split("#")[0].rstrip()
            if not href.split("#")[0]:
                continue
            res = req.get(target if target != BASE else BASE + "/")
            if res.status >= 400:
                problems.append(f"[link] {href} → HTTP {res.status}")

        check_context.close()
        browser.close()

    server.shutdown()

    print(f"점검 페이지 {len(pages)}개 · 데스크톱 1280 / 모바일 390")
    if problems:
        print(f"\n문제 {len(problems)}건:")
        for line in problems:
            print(" -", line)
        return 1
    print("문제 없음: 콘솔 오류 0, 깨진 이미지 0, 깨진 내부 링크 0, 가로 넘침 0")
    print(f"화면 저장: {SHOTS}")
    return 0


if __name__ == "__main__":
    sys.exit(run())
