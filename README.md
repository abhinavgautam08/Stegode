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

Stegode is an open-source, unified social, developer collaboration, direct messaging, and video meeting platform built with **Django 5.2**, **prebuilt Tailwind CSS**, and a crisp **matte charcoal (`#111115`) & warm orange (`#fb923c`)** design system whose colors and social buttons are live-editable from Django Admin.

> **Why "Stegode"?** From the Greek root ***Stege* (Στέγη = Roof)** + **Code** — literally ***"Code Under One Roof."***

## Vision & Status

| Pillar | Status | Highlights |
| --- | --- | --- |
| **Social Networking** | Live | Profiles (`/<username>/`), social links, friends, posts with Markdown/code blocks, `@mention` notifications, likes, bookmarks |
| **Messaging / Chat** | Live | 1-to-1 inbox, image/file attachments (5 MB), online status dot, live `typing...` indicator, read receipts (`✓`/`✓✓`), 4s polling |
| **Developer Hub** | Live | Repositories (public/private), code file browser & full CRUD editor, README previews, issues & labels |
| **Video Meetings** | Live | Meeting rooms with unique codes, scheduling, browser camera/mic/screen-share preview, copy invite link |
| **Roadmap** | Planned | Group chat, Pull Requests & code diffs inside Hub, multi-user WebRTC signaling |

---

## Key Features Live Today

- **Unified Design System & Admin Live Theming**
  - Matte charcoal canvas (`#111115` / `#16171d`), dynamic accent colors (`SiteSettings`), architectural blueprint frame lines, and **Signal Type** neon flicker accents
  - Signature **`Zeyada`** brand logo + **`Edu QLD Hand`** heading accents and prebuilt minified **`static/css/tailwind.css`** (zero CDN warning, fast page loads)
  - Arched doorway hero with drifting module columns and alternating 2-column **Features** rows for guests; clean feed & minimal footer for signed-in users
  - Global **`Ctrl+K` / `Cmd+K` Command Palette** modal with arrow-key navigation and instant jump to any page or live search
  - Dynamic SVG favicon (`static/img/favicon.svg`) and per-user profile-picture favicon on `/<username>/`
- **Authentication, Encryption & Security**
  - Sign in / sign up with password (show/hide toggle), **GitHub OAuth**, or **session-based QR Login**
  - Returning-user greeting (`Welcome` vs. `Welcome Back`) and logout redirect to `/`
  - **Auth Lockdown:** core pages (`/post/<slug>/`, `/hub/`, `/<username>/`, `/chat/`, `/meetings/`, `/admin/`) require login, and guest search never exposes user accounts
  - **Encrypted 2FA Secrets** (`utils/encryption.py`, Fernet AES/HMAC) + safe `secrets.choice` 6-digit OTPs
  - **Real OTP Password Reset** (`/accounts/forgot-password/` → `/accounts/reset-password/<id>/`) wired to SMTP with resend & expiry checks
  - **Cache-Based Rate Limiting** (`utils/rate_limit.py`) on login, 2FA, QR login, OTP resend, and password reset
  - **Active Session Security:** one-click **Log out all other devices** from Profile
  - Hardened cookies (`HttpOnly`, `SameSite=Lax`, production HTTPS flags + HSTS) and `CODEOWNERS`-protected security/deploy files
- **Role Hierarchy (`Super Admin → Admin → User`)**
  - **Super Admin** (`is_superuser`): **white** verified tick (`#f8fafc`), full control including `SiteSettings` and role promotion
  - **Admin** (`is_staff`): **green** verified tick (`#4ade80`), manages regular users & content (cannot edit/suspend/delete Super Admins or edit `SiteSettings`)
  - **User** (member): **blue** verified tick (`#60a5fa`), plus sleek hexagonal `</>` badge for GitHub contributors
- **Rich Content & Discovery**
  - Safe Markdown-lite rendering (`blog/templatetags/stegode_text.py`) supporting fenced code blocks, inline code, bold/italic, safe links, and clickable `@mentions` with instant notifications
  - Automatic WebP image conversion via Pillow (`utils/image_utils.py`)
  - Ranked **`/contributors/` Leaderboard** with commit sort & minimum-commit filter
- **Modern Django Admin**
  - Custom matte charcoal login (`/admin/login/` with QR Login) and high-contrast dashboard with singleton **Site Settings** (live theme colors & social connect links)
  - Admin-only GraphQL explorer (`graphene-django`) at `/ql`

---

## Tech Stack

- **Backend:** Python 3.12, Django 5.2.4, Gunicorn, WhiteNoise
- **Database & Cache:** SQLite (configurable via `DATA_DIR`), Django `LocMemCache`
- **Frontend:** Django Templates, prebuilt Tailwind CSS v3, Bootstrap Icons, Google Fonts (`Zeyada`, `Edu QLD Hand`), custom CSS (`static/css/liquid-glass.css`)
- **Security & Utilities:** `cryptography` (Fernet), `pyotp`, `qrcode`, `Pillow` (WebP), `requests`, `django-ipware`, `python-dotenv`, `graphene-django`

---

## Quick Route Map

| Route | Access | What It Shows |
| --- | --- | --- |
| `/` | Public | Arched hero & features (guests) or Latest Posts feed (logged in) |
| `/about/` · `/contact/` · `/contributors/` | Public | Info pages and ranked GitHub Contributors leaderboard |
| `/accounts/login/` · `/register/` · `/qr-login/` · `/github/login/` | Public | Password, GitHub OAuth, and QR login flows |
| `/accounts/forgot-password/` · `/reset-password/<id>/` | Public | Real 6-digit OTP email password reset flow |
| `/post/<slug>/` · `/saved/` · `/my-posts/` | Login | Markdown post & comments view, bookmarks, author manager |
| `/accounts/profile/` · `/<username>/` | Login | Profile (edit avatar, social links, 2FA, logout other devices) & public profile |
| `/accounts/my-friends/` · `/friend-requests/` · `/notifications/` | Login | Friends, flat Received/Sent tabs, and `@mention`/activity notifications |
| `/chat/` · `/chat/<id>/` | Login | 1-to-1 messaging with attachments, typing indicator, online dot & `✓✓` receipts |
| `/hub/` | Login | Developer Hub (repos, file CRUD, README previews, issues) |
| `/meetings/` | Login | Video Meetings (room codes, WebRTC preview, screen share, delete history) |
| `/api/` | Public | Interactive JSON API docs (`cURL`, Python, JavaScript) + Bearer token auth |
| `/admin/` | Staff | Modern Stegode Admin & Super Admin `SiteSettings` |
| `/ql` | Staff | Admin-only GraphQL explorer |

---

## Local Setup

### Option 1: Docker Compose (Recommended)
```bash
git clone https://github.com/abhinavgautam08/Stegode.git
cd Stegode
cp .env.example .env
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

- **Project config package:** `config/` (`settings.py`, `urls.py`, `wsgi.py`, `asgi.py`, `schema.py`).
- **Embarko Auto-Deploy (`.github/workflows/deploy-embarko.yml`):** Generates `embarko.json` from the `EMBARKO_APP_ID` GitHub Secret and deploys **4 times daily** (within Embarko's 5/day free limit) using `EMBARKO_DEPLOY_TOKEN`.
- **PR Checks (`.github/workflows/ci.yml`):** Runs `manage.py check` and `makemigrations --check --dry-run` on every push and PR.
- **Protected Files (`.github/CODEOWNERS`):** Auth, encryption, admin, `config/`, and deploy files require `@abhinavgautam08` approval.

---

## Contributing & Security

- Read [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), and [ARCHITECTURE.md](ARCHITECTURE.md) before opening a pull request.
- Report security issues privately via [SECURITY.md](SECURITY.md) — never in public issues.

## Contributors

Thank you to everyone contributing to Stegode! This badge updates automatically from GitHub:

<a href="https://github.com/abhinavgautam08/Stegode/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=abhinavgautam08/Stegode" alt="Stegode Contributors" />
</a>

## License

This project is licensed under the [MIT License](LICENSE).
