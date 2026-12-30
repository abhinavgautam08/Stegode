<p align="center">
  <img src="static/img/stegode-banner.svg" alt="Stegode — Social, Code, Chat &amp; Meetings" width="100%">
</p>

<p align="center">
  <strong>Code Under One Roof — share, connect, build, and meet in one workspace.</strong>
</p>

<p align="center">
  <a href="https://stegode.embarko.app/">Live Preview</a> ·
  <a href="https://github.com/abhinavgautam08/Stegode/issues">Issues</a> ·
  <a href="CONTRIBUTING.md">Contributing</a> ·
  <a href="ARCHITECTURE.md">Architecture</a> ·
  <a href="DSA_GUIDE.md">DSA Guide</a> ·
  <a href="SECURITY.md">Security</a> ·
  <a href="LICENSE">MIT License</a>
</p>

---

Stegode is an open-source, unified social, developer collaboration, direct messaging, and video meeting platform built with **Django 5.2**, **Neon PostgreSQL**, **Upstash Redis**, and **prebuilt Tailwind CSS** — with a minimal matte charcoal design system whose theme colors, social links, and cursor-revealed footer wordmark are live-editable from Django Admin.

> **Why "Stegode"?** From the Greek root ***Stege* (Στέγη = Roof)** + **Code** — literally ***"Code Under One Roof."***

## Vision & Status

| Pillar | Status | Highlights |
| --- | --- | --- |
| **Social Networking** | Live | Profiles (`/<username>/`), live GitHub avatars, OG share thumbnails, contributor commit heatmap, friends search, Markdown posts & `@mentions` |
| **Messaging / Chat** | Live | 1-to-1 container-free chat, 5 MB file/image attachments, online dot, live `typing...` indicator, read receipts (`✓`/`✓✓`), 4s polling |
| **Developer Hub** | Live | Public/private repos, full file CRUD, **Pull Requests** with `difflib` diff viewer, review comments & merge, issues & labels |
| **Video Meetings** | Live | Room codes, multi-user peer-to-peer **WebRTC signaling relay**, screen sharing, delete history |
| **Team & Public API** | Live | **Employees & Contributors** dashboard (`/accounts/team/`) + Public & Bearer-token JSON API (`/api/`) |
| **Roadmap** | Planned | Group chat rooms (Issue #5) |

---

## Key Features Live Today

- **Minimal Design System & Live Admin Theming**
  - Seamless header & footer (no harsh divider lines), prebuilt minified **`static/css/tailwind.css`**, **`Zeyada`** logo, **`Edu QLD Hand`** accents, and **Signal Type** neon flicker
  - Arched doorway hero with curved SVG text arcs & drifting module wall
  - **Cursor-revealed outlined wordmark** behind the guest footer — editable (`footer_wordmark`, `footer_tagline`, colors, social links) in **Admin → Site Settings**
  - Context-aware **header search** (`Posts/Users`, `Repos`, `Room Code`, `GitHub user`, and **`Friends` by username/name**) + global **`Ctrl+K` / `Cmd+K` Command Palette**
  - Dynamic SVG favicon and **Open Graph / Twitter Card** share thumbnails on every profile (`/<username>/`)
- **GitHub-Only Auth, QR Login & Security**
  - Unified **Continue with GitHub** button handles both sign-in & sign-up (no password form for regular users); auto-syncs GitHub link & uses live **GitHub CDN avatars** (`github.com/<username>.png`) with clean initial fallback
  - **Session-based QR Login** (`/accounts/qr-login/`) + **device-aware in-app QR Scanner** (`/accounts/qr-scan/`: camera-first on mobile via native `BarcodeDetector`, paste-first on desktop)
  - **Encrypted 2FA Secrets** (`utils/encryption.py`, Fernet AES/HMAC) with white transparent QR code & copyable key
  - **Rate Limiting** (`utils/rate_limit.py`) backed by **Upstash Redis** (or `LocMemCache` locally)
  - **Active Session Security:** one-click **Log out all other devices** (shown only when logged in on multiple devices)
  - **Public Read-Only vs. Login-Only:** guests can browse public posts, repos, profiles (email/phone hidden), contributors, and `/api/`; private items and actions require login
  - `CODEOWNERS`-protected security/auth/admin/deploy files & hardened HTTPS/HSTS cookies
- **Role Hierarchy & Contributor Stats**
  - **Super Admin** (`is_superuser`): **white** tick (`#f8fafc`), full control including `SiteSettings`
  - **Admin** (`is_staff`): **green** tick (`#4ade80`), manages users, content, and **Team & Contributors** (`/accounts/team/`)
  - **User** (member): **blue** tick (`#60a5fa`), plus hexagonal `</>` badge and **compact year commit heatmap** (total commits, busiest day, weekly avg, hover tooltips) on both `/accounts/profile/` and `/<username>/`
- **Rich Content & Developer Collaboration**
  - Safe Markdown-lite (`blog/templatetags/stegode_text.py`) with fenced code blocks, inline code, links, and clickable `@mention` notifications
  - **Pull Requests & Code Review** inside `/hub/` with unified `difflib` diffs, review comments, and one-click merge
  - **Multi-User WebRTC Meetings** via lightweight cache signaling (`/meetings/<code>/signal/`) — no Redis/Channels daemon required
  - **Public & Token-Auth JSON API** (`/api/`) with interactive **cURL / Python / JavaScript** docs and 7-day signed Bearer tokens

---

## Tech Stack

- **Backend:** Python 3.12, Django 5.2.4, Gunicorn, WhiteNoise
- **Database:** **Neon PostgreSQL** (`DATABASE_URL` + `psycopg[binary]`), falls back to SQLite locally if unset
- **Cache & Live State:** **Upstash Redis** (`REDIS_URL` with TLS `rediss://` + `redis`), falls back to `LocMemCache` if unset
- **Frontend:** Django Templates, prebuilt Tailwind CSS v3, Bootstrap Icons, Google Fonts (`Zeyada`, `Edu QLD Hand`), custom CSS (`static/css/liquid-glass.css`)
- **Security & Utilities:** `cryptography` (Fernet), `pyotp`, `qrcode`, `Pillow`, `requests`, `django-ipware`, `python-dotenv`, `graphene-django`

---

## Quick Route Map

| Route | Access | What It Shows |
| --- | --- | --- |
| `/` | Public | Curved-text hero (guests) or minimal Latest Posts feed (logged in) |
| `/about/` · `/contact/` · `/contributors/` | Public | Name origin ("Code Under One Roof"), contact form, ranked Contributors leaderboard |
| `/accounts/github/login/` · `/accounts/login/` | Public | Unified GitHub OAuth sign-in/sign-up (`/accounts/register/` redirects here) |
| `/accounts/qr-login/` · `/accounts/qr-scan/` | Public / Login | QR Login code display & mobile-first in-app QR scanner |
| `/post/<slug>/` · `/saved/` · `/my-posts/` | Public / Login | Markdown post & comments (read public; write requires login) |
| `/accounts/profile/` · `/<username>/` | Login / Public | Profile & public profile with GitHub avatar, role tick, `</>` badge & commit heatmap |
| `/accounts/my-friends/` · `/friend-requests/` · `/notifications/` | Login | Friends (searchable in header), flat Received/Sent tabs, notifications |
| `/chat/` · `/chat/<id>/` | Login | Container-free 1-to-1 chat with attachments, typing, online dot & `✓✓` receipts |
| `/hub/` | Public / Login | Developer Hub (repos, file CRUD, PRs with diffs & review comments, issues) |
| `/meetings/` | Login | Video Meetings (multi-user WebRTC signaling, screen share, delete history) |
| `/accounts/team/` | Staff | Employee & Contributor Management dashboard |
| `/api/` | Public | Interactive JSON API docs (`cURL`, Python, JavaScript) + Bearer token auth |
| `/admin/` | Staff | Stegode Admin & Super Admin `SiteSettings` (colors, footer wordmark, social links) |
| `/ql` | Staff | Admin-only GraphQL explorer |

---

## Local Setup

### Option 1: Docker Compose (Recommended)
```bash
git clone https://github.com/abhinavgautam08/Stegode.git
cd Stegode
cp .env.example .env   # add GITHUB_CLIENT_ID/SECRET (+ optional DATABASE_URL & REDIS_URL)
docker compose up --build
```

### Option 2: Local Python Virtualenv
```bash
git clone https://github.com/abhinavgautam08/Stegode.git
cd Stegode
python3.12 -m venv venv
source venv/bin/activate   # Windows: .\venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

### Running Tests & Rebuilding Tailwind
```bash
python manage.py test accounts hub blog
npx tailwindcss@3 -i static/css/tailwind-input.css -o static/css/tailwind.css --minify
```

Open **http://127.0.0.1:8000/**

---

## Deployment & Auto-Deploy

- **Project config package:** `config/` (`settings.py`, `urls.py`, `wsgi.py`, `asgi.py`, `schema.py`, `api_views.py`).
- **Embarko Auto-Deploy (`.github/workflows/deploy-embarko.yml`):** Generates `embarko.json` from `secrets.EMBARKO_APP_ID` and deploys **twice daily** (`12:00 PM` & `6:00 PM IST`) using `secrets.EMBARKO_DEPLOY_TOKEN`.
- **PR Checks (`.github/workflows/ci.yml`):** Runs `manage.py check` and `makemigrations --check --dry-run` on every push and PR.
- **Protected Files (`.github/CODEOWNERS`):** Auth, encryption, admin, `config/`, and deploy files require `@abhinavgautam08` approval.

---

## Contributing & Security

- Read [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), [ARCHITECTURE.md](ARCHITECTURE.md), and [DSA_GUIDE.md](DSA_GUIDE.md) before opening a pull request.
- Report security issues privately via [SECURITY.md](SECURITY.md) — never in public issues.

## Contributors

Thank you to everyone contributing to Stegode! This badge updates automatically from GitHub:

<a href="https://github.com/abhinavgautam08/Stegode/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=abhinavgautam08/Stegode" alt="Stegode Contributors" />
</a>

## License

This project is licensed under the [MIT License](LICENSE).
