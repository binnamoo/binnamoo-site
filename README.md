# binnamoo.com — 사이트 구조와 관리 안내

사진 · 시 · 에세이를 모으는 개인 사이트입니다. 작품 인화 문의(프린트 판매) 기능은 만들어 두었지만
**2026-12-03 영우 님 요청으로 지금은 화면에서 숨긴 상태**입니다(아래 4-1 참고).
**B안 — 차분한 암실**(`../prototypes/dark-room.html`)의 분위기를 그대로 살려 실제 사이트로 만들었습니다.

- 정적 HTML 을 미리 만들어 두는 구조입니다. 서버 프로그램이나 데이터베이스가 없습니다.
- 글·사진은 `content/` 폴더의 파일로 저장되고, 관리 화면(`/admin/`)에서 고치면 GitHub 에 커밋됩니다.
- Cloudflare Pages 가 GitHub 의 변경을 감지해 `python3 build.py` 를 실행하고 `dist/` 를 배포합니다.
- **비용 0원**: Cloudflare Pages 무료 한도(월 500회 배포, 무제한 요청) 안에서 운영됩니다.

---

## 1. 폴더 구조

```
site/
├── build.py                 사이트 생성기 (Python 표준 라이브러리만 사용, 설치할 것 없음)
├── content/                 ← 글이 저장되는 곳 (관리 화면이 이 파일들을 고칩니다)
│   ├── site.json            사이트 설정 (이름, 첫 화면 문구, 소개, 연락처, 프린트 안내)
│   ├── photos/*.md          사진 1장 = 파일 1개 (제목·날짜·촬영지·필름·인화 여부…)
│   ├── poems/*.md           시 1편 = 파일 1개
│   └── essays/*.md          에세이 1편 = 파일 1개
├── static/                  그대로 복사되는 것들
│   ├── css/style.css        디자인 (색·글꼴·여백)
│   ├── js/main.js           모바일 메뉴, 프린트 문의 폼(지금은 숨김)
│   ├── uploads/             사진 파일 (관리 화면에서 올리면 여기에 저장됩니다)
│   ├── admin/index.html     관리 화면 (Sveltia CMS)
│   ├── admin/config.yml     관리 화면의 입력 항목 정의
│   └── _headers             보안·캐시 헤더 (Cloudflare Pages 용)
├── tools/verify.py          빌드 결과 점검 스크립트 (개발용, 배포와 무관)
├── dist/                    빌드 결과물 (자동 생성, git 에 올리지 않음)
└── README.md                이 문서
```

### 만들어지는 페이지

| 주소 | 내용 |
|---|---|
| `/` | 첫 화면 — 히어로 · 최근 사진 · 시 한 편 · 최근 에세이 · 소개 + 아카이브 안내 |
| `/photos/` | 사진 전체 (2열 매거진 배치) |
| `/photos/<주소>/` | 사진 1장 크게 보기 + 촬영 정보 |
| `/poems/`, `/poems/<주소>/` | 시 목록 / 시 한 편 읽기 |
| `/essays/`, `/essays/<주소>/` | 에세이 목록 / 에세이 읽기 |
| `/about/` | 소개 + 아카이브 안내 |
| `/admin/` | 관리 화면 (검색엔진에 노출되지 않게 설정됨) |
| `/feed.xml`, `/sitemap.xml`, `/robots.txt` | RSS · 사이트맵 · 검색 로봇 안내 |

사진 주소는 제목에서 자동으로 만들어집니다(예: 「겨울 항구」 → `/photos/gyeoul-hanggu/`).
주소를 고정하고 싶으면 관리 화면의 **주소 이름** 칸에 영문을 적어 두면 됩니다.

---

## 2. 처음 배포하기 (한 번만)

### 2-1. GitHub 저장소 만들기 — `binnamoo/binnamoo-site`

1. github.com 에 로그인한 뒤 **New repository** → 이름 `binnamoo-site` → **Public** → Create.
   (Public 이어야 Cloudflare Pages 무료로 CMS 로그인이 됩니다.)
2. 이 `site/` 폴더를 그 저장소로 올립니다. **이미 git 저장소로 초기화되어 있고 첫 커밋도 들어 있습니다.** 터미널에서:

```bash
cd site
git remote add origin https://github.com/binnamoo/binnamoo-site.git
git branch -M main
git push -u origin main
```

> 처음부터 다시 올리는 경우에만 `git init` … `git commit` 을 먼저 하면 됩니다.
> `dist/` 는 `.gitignore` 에 들어 있어 올라가지 않습니다. Cloudflare 가 직접 만듭니다.

### 2-2. Cloudflare Pages 연결

1. Cloudflare 대시보드 → **Workers & Pages** → **Create** → **Pages** → **Connect to Git**.
2. `binnamoo-site` 저장소 선택 → **Begin setup**.
3. 빌드 설정:

| 항목 | 값 |
|---|---|
| Production branch | `main` |
| Framework preset | **None** |
| Build command | `python3 build.py` |
| Build output directory | `dist` |

4. **Save and Deploy**. 1~2분 뒤 `binnamoo-site.pages.dev` 주소로 사이트가 열립니다.

> Python 은 Cloudflare 빌드 환경에 기본 설치되어 있습니다(3.13). `build.py` 는 외부 패키지를 쓰지 않아
> 설치 단계가 없고, 인터넷이 느려도 빌드가 실패할 일이 거의 없습니다.

### 2-3. 도메인 `binnamoo.com` 연결

1. Pages 프로젝트 → **Custom domains** → **Set up a domain** → `binnamoo.com` 입력.
2. 같은 Cloudflare 계정에서 산 도메인이므로 DNS 가 자동으로 잡힙니다. `www.binnamoo.com` 도 함께 추가하면 좋습니다.
3. 인증서 발급까지 몇 분 걸립니다. 이후 `https://binnamoo.com` 으로 열립니다.

---

## 3. 관리 화면(CMS)으로 글 올리기

주소: **`https://binnamoo.com/admin/`** (휴대폰 사파리에서도 됩니다)

화면 왼쪽에 **사진 · 시 · 에세이 · 사이트 설정** 네 가지가 있습니다.
`New 사진` 을 눌러 제목·날짜·사진을 넣고 **Save**(또는 Publish)하면, GitHub 에 커밋되고
1~2분 뒤 사이트에 반영됩니다.

### 로그인 방법 — 두 가지 중 하나

**① 액세스 토큰 (가장 빠름, 2분)**

1. `/admin/` 화면에서 **Sign In Using Access Token** 클릭.
2. 안내되는 링크를 누르면 GitHub 토큰 발급 화면이 열립니다. (권한이 미리 선택되어 있습니다)
   - Fine-grained token: Repository access → **Only select repositories** → `binnamoo-site`,
     Permissions → **Contents: Read and write**, **Pull requests: Read and write**.
3. **Generate token** → 나온 문자열을 복사해 관리 화면에 붙여 넣습니다.
4. 토큰은 그 브라우저에 저장되어 다음부터는 다시 묻지 않습니다. (만료되면 같은 방법으로 새로 발급)

**② GitHub 앱 로그인 (한 번만 설정하면 계정 선택만으로 로그인)**

Sveltia CMS 가 제공하는 인증 서버(`sveltia-cms-auth`)를 Cloudflare Workers 에 올려 쓰는 방식입니다.
GitHub 에서 앱을 하나 등록하고 Worker 주소를 `admin/config.yml` 의 `base_url` 에 적으면,
이후에는 **Sign In with GitHub** 버튼 한 번으로 로그인됩니다.
설정 순서는 <https://github.com/sveltia/sveltia-cms-auth> 에 그대로 나와 있습니다.
(혼자 쓰는 사이트라면 ①로 충분합니다.)

### 사진 올릴 때

- 사진 파일은 **긴 변 2500px 이하**, 파일 10MB 이하를 권합니다. (원본을 그대로 올리면 페이지가 무거워집니다)
- **사진 설명(alt)** 은 화면 읽기 프로그램과 검색에 쓰입니다. "안개 낀 바다 위의 작은 목선"처럼 한 줄 적어 주세요.
- **첫 화면에 크게 걸기** 를 켜면 첫 화면 갤러리에 먼저 나옵니다. (6장까지)
- **인화 문의 받기** 는 지금은 사이트 화면에 나오지 않습니다. 값은 그대로 저장되며, 프린트 메뉴를 다시 켭 때(`4-1`) 쓰입니다.

### 시·에세이 쓸 때

- **시**: 연과 연 사이는 빈 줄로 띄우면 그대로 살아납니다.
- **에세이**: 빈 줄로 문단을 나누고, `## 소제목` 으로 중간 제목을 넣을 수 있습니다.

---

## 4. 프린트 문의 폼 연결 (지금은 숨김)

> **지금은 프린트 메뉴를 꺼 두었습니다.** 2026-12-03 영우 님 요청("프린트 메뉴는 나중에 넣어야할 것 같아")에 따라
> 메뉴·버튼·인화 안내·문의 폼이 사이트에 나오지 않고, 소개 옆에는 조용한 `ARCHIVE` 안내 카드가 대신 놓입니다.
> 사진 데이터의 `print_available`, 사이트 설정의 `print`·`contact` 값은 지우지 않고 그대로 두었습니다.

### 4-1. 다시 켜는 방법

1. `build.py` 맨 위의 `PRINT_ENABLED = False` 를 `True` 로 바꿉니다.
2. `python3 build.py` 로 다시 만들거나, GitHub 에 올려 Cloudflare 가 빌드하게 합니다.
3. 메뉴·히어로 버튼·사진 카드의 `인화 가능` 표시·사진 페이지의 `이 작품 프린트 문의`·소개/문의 폼·필름 띠의 `프린트 문의` 가 한꺼번에 돌아옵니다.

### 4-2. 폼 연결 (켜 둔 때)

지금은 **메일 앱으로 보내기**로 설정되어 있습니다. (사이트 설정 → 연락처 → 이메일)
보내기 버튼을 누르면 메일 앱이 열리고 내용이 채워집니다. 받는 주소는 `hello@binnamoo.com` 으로 되어 있으니
실제 쓰실 주소로 바꿔 주세요.

폼 서비스를 쓰면 메일 앱 없이 바로 접수됩니다. **사이트 설정 → 연락처** 에서:

| 서비스 | `폼 전송 주소` | `폼 서비스 키` |
|---|---|---|
| [Formspree](https://formspree.io) (무료 월 50건) | `https://formspree.io/f/abcdwxyz` | 비워 둠 |
| [Web3Forms](https://web3forms.com) (무료 월 250건) | `https://api.web3forms.com/submit` | 발급받은 access key |

- 주소를 넣으면 폼이 그쪽으로 전송되고, 비우면 다시 메일 앱 방식으로 돌아갑니다.
- Cloudflare Email Routing 으로 `hello@binnamoo.com` 을 실제 메일함으로 넘겨 두면
  메일 앱 방식도 그대로 쓸 수 있습니다 (Cloudflare → Email → Email Routing, 무료).

---

## 5. 직접 고치고 확인하기

```bash
cd site
python3 build.py            # dist/ 생성 (약 0.1초)
cd dist && python3 -m http.server 8000   # http://localhost:8000 에서 미리보기
```

빌드 결과 점검(콘솔 오류·깨진 이미지·깨진 링크·가로 넘침)은 Playwright 가 설치된 환경에서:

```bash
python3 tools/verify.py     # screenshots/ 에 데스크톱·모바일 화면이 저장됩니다
```

### 디자인 손보기

- 색·글꼴·여백: `static/css/style.css` 맨 위 `:root` 의 값만 바꾸면 전체에 반영됩니다.
  (`--bg` 배경, `--ivory` 글자, `--accent` 강조색)
- 첫 화면 문구: 관리 화면 → 사이트 설정 → 첫 화면
- 문의 폼의 진행 순서(STEP 01~03): 사이트 설정 → 프린트 문의 (프린트 메뉴를 켠 때만 보입니다)

---

## 6. 지금 들어 있는 내용은 예시입니다

- 사진 7장, 시 4편, 에세이 4편은 **예시**입니다. `../prototypes/assets/` 의 이미지를 그대로 쓴 것이고,
  실제 사진과 글로 바꾸면 됩니다.
- 바닥글의 "이 사이트는 예시 사진과 글로 꾸민 초기 버전입니다…" 문구는
  **사이트 설정 → 바닥 안내 문구** 에서 지우거나 바꿔 주세요.
- 예시를 지우는 방법: 관리 화면에서 각 항목을 열고 **Delete**. (파일이 지워지고 사이트에서도 빠집니다)

---

## 7. 나중에 붙이면 좋은 것

- **사진 원본 보관**: 원본은 Google Drive 에 두고, 사이트에는 긴 변 2500px 정도만 올리는 방식.
- **이미지 최적화**: 사진이 많아지면 Cloudflare Images(유료)나 빌드 시 썸네일 생성을 붙일 수 있습니다.
- **인화 주문 결제**: 지금은 프린트 메뉴 자체를 쉬고 있습니다. 나중에 켠 뒤 필요해지면 Stripe 결제 링크나 스마트스토어로 연결.
- **검색 노출**: 배포 후 [Google Search Console](https://search.google.com/search-console) 과
  [네이버 서치어드바이저](https://searchadvisor.naver.com) 에 `binnamoo.com` 과 `/sitemap.xml` 을 등록.
