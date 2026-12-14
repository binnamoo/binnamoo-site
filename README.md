# binnamoo.com — 사이트 구조와 관리 안내

사진 · 글을 모으는 개인 사이트입니다.
**2026-12-14 부터 암실 블랙 버전(`darkroom/`)이 `https://binnamoo.com` 에 올라가 있습니다.**
(영우 님 요청: "블랙버전을 빈나무닷컴에 연결시켜줘. 다른 사람들의 의견을 들어보기 위해서야.")

- 정적 HTML 을 그대로 배포하는 구조입니다. 서버 프로그램이나 데이터베이스가 없습니다.
- Cloudflare Pages 가 GitHub(`binnamoo/binnamoo-site`, `main`)의 변경을 감지해
  `python3 build.py` 를 실행하고 `dist/` 를 배포합니다.
- **비용 0원**: Cloudflare Pages 무료 한도(월 500회 배포, 무제한 요청) 안에서 운영됩니다.

---

## 1. 폴더 구조

```
site/
├── build.py                 배포본 만들기 (Python 표준 라이브러리만 사용, 설치할 것 없음)
├── darkroom/                ← 지금 사이트에 나가는 암실 블랙 버전 (정적 HTML)
│   ├── index.html           첫 화면
│   ├── gallery.html         사진 갤러리 (MONO · COLOR · SNAP · MEMORY 로 이어짐)
│   ├── gallery/*.html       사진 모음 4개
│   ├── travel.html          여행
│   ├── poem.html            포토 포엠
│   ├── essay.html           에세이 목록
│   ├── essay-view.html      에세이 한 편
│   ├── beoh.html            소개
│   ├── 404.html             없는 주소로 들어왔을 때
│   └── assets/              style.css (디자인) · site.js (메뉴 · 작품 크게 보기)
├── static/                  그대로 dist/ 로 복사되는 것들
│   ├── admin/index.html     관리 화면 (Sveltia CMS)
│   ├── admin/config.yml     관리 화면의 입력 항목 정의
│   ├── uploads/             관리 화면에서 올린 사진이 저장되는 곳
│   ├── css/ · js/           밝은 B안(이전 버전)의 디자인 파일 — 지금은 쓰지 않지만 남겨 둠
│   └── _headers             보안·캐시 헤더 (Cloudflare Pages 용)
├── content/                 관리 화면이 고치는 글·사진 파일 (지금 버전에서는 화면에 나오지 않음)
├── tools/verify.py          빌드 결과 점검 (개발용, 배포와 무관)
├── dist/                    배포본 (자동 생성, git 에 올리지 않음)
└── README.md                이 문서
```

### build.py 가 하는 일

1. `darkroom/` 의 HTML · CSS · JS 를 `dist/` 로 복사
2. `static/` (`/admin/` 관리 화면, `/uploads/` 사진, `_headers`) 을 `dist/` 로 복사
3. 옛 주소 안내(`_redirects`) · `robots.txt` · `sitemap.xml` 을 만들어 `dist/` 에 둠
4. `dist/` 안의 내부 링크가 모두 실제 파일을 가리키는지 확인 (깨져 있으면 빌드 실패)

### 지금 사이트에 나가는 주소

| 주소 | 내용 |
|---|---|
| `/` | 첫 화면 — 큰 사진 · 최근 사진 8장 · 최근 시/에세이 |
| `/gallery`, `/gallery/mono` · `color` · `snap` · `memory` | 사진 갤러리 |
| `/travel` | 여행 |
| `/poem` | 포토 포엠 |
| `/essay`, `/essay-view` | 에세이 목록 / 한 편 |
| `/beoh` | 소개 |
| `/admin/` | 관리 화면 (검색엔진에 노출되지 않게 설정됨) |
| `/robots.txt`, `/sitemap.xml` | 검색 로봇 안내 · 사이트맵 |

주소에 `.html` 을 붙여도 됩니다(`/poem.html` → `/poem` 으로 자동 이동, Cloudflare Pages 기본 동작).
옛 주소는 새 주소로 301 로 넘어갑니다 (`_redirects`):

```
/photos/*  → /gallery
/poems/*   → /poem
/essays/*  → /essay
/about/*   → /beoh
/feed.xml  → /
```

---

## 2. 배포 설정 (Cloudflare Pages)

| 항목 | 값 |
|---|---|
| 저장소 | `binnamoo/binnamoo-site` (Public) |
| Production branch | `main` |
| Framework preset | None |
| Build command | `python3 build.py` |
| Build output directory | `dist` |
| 도메인 | `binnamoo.com` (+ `www`) |

`main` 에 커밋을 올리면 1~2분 뒤 자동으로 새 버전이 나갑니다.
`.gitignore` 에 `dist/` 가 들어 있어 배포본은 git 에 올라가지 않습니다 — Cloudflare 가 직접 만듭니다.

---

## 3. 글·사진 고치기

### 3-1. 페이지 글자 고치기 (지금 버전)

지금 버전은 `darkroom/` 안의 HTML 에 글과 사진 주소가 직접 적혀 있습니다.
바꾸고 싶은 문장을 그 파일에서 찾아 고치고 `main` 에 올리면 그대로 반영됩니다.

- 색·글꼴·여백: `darkroom/assets/style.css` 맨 위 변수(`--bg: #121213`, `--ink`, `--serif` …)
- 메뉴 이름·순서: 각 HTML 의 `<nav class="nav">` 부분과 `darkroom/assets/site.js`
- 사진: 지금은 Unsplash 의 예시 사진 주소가 들어 있습니다. 실제 사진으로 바꾸려면
  파일을 `darkroom/assets/photos/` 같은 폴더에 넣고 `<img src="...">` 주소를 그 파일로 바꿉니다.

### 3-2. 관리 화면(CMS)은 그대로 살아 있습니다

**`https://binnamoo.com/admin/`** — 화면과 로그인, 사진·시·에세이 입력 칸은 이전과 똑같이 동작합니다.
다만 **지금 배포본은 `darkroom/` 의 고정된 HTML 이라, 관리 화면에서 저장한 글이 사이트 화면에 나타나지는 않습니다.**
(저장은 `content/` 폴더에 그대로 쌓입니다. 밝은 B안으로 돌아가면 그때 그대로 다시 나옵니다.)

로그인 방법은 예전과 같습니다 — **Sign In Using Access Token**(GitHub 토큰) 또는 GitHub 앱 로그인.

---

## 4. 밝은 B안(이전 버전)으로 되돌리기

이전 버전(`/photos/` · `/poems/` · `/essays/` · `/about/`, `content/` 의 글로 만들어지던 사이트)은
커밋 `b780c23` 에 그대로 남아 있습니다. 되돌리려면:

```bash
git checkout b780c23 -- build.py static/css static/js README.md
git commit -m "밝은 B안으로 되돌림"
git push origin main
```

(또는 GitHub 에서 `b780c23` 커밋의 `build.py` 를 열어 되돌려도 됩니다. `content/` 는 지금도 그대로입니다.)

---

## 5. 직접 확인하기

```bash
cd site
python3 build.py          # dist/ 생성
python3 tools/verify.py   # 모든 페이지·CSS·JS·링크가 200 인지 확인, /admin/ 보존 확인
cd dist && python3 -m http.server 8000    # http://localhost:8000 에서 미리보기
```

---

## 6. 지금 들어 있는 내용은 예시입니다

- 사진은 Unsplash 의 예시 이미지를 인터넷 주소로 불러옵니다. 실제 작품 사진으로 바꾸면 됩니다.
- 시·에세이 글도 예시 문장입니다. 실제 글로 바꾸면 됩니다.
- 바닥글의 `BINNAMOO · BEOH` / `사진과 문장으로 남기는 하루의 기록` 은 각 HTML 의 `<footer>` 에 있습니다.

---

## 7. 나중에 붙이면 좋은 것

- **사진 원본 보관**: 원본은 Google Drive 에 두고, 사이트에는 긴 변 2500px 정도만 올리는 방식.
- **이미지 최적화**: 사진이 많아지면 Cloudflare Images(유료)나 빌드 시 썸네일 생성을 붙일 수 있습니다.
- **검색 노출**: [Google Search Console](https://search.google.com/search-console) 과
  [네이버 서치어드바이저](https://searchadvisor.naver.com) 에 `binnamoo.com` 과 `/sitemap.xml` 을 등록.
