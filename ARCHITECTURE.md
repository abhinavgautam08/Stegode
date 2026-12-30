# Architecture Overview

A quick map for contributors so you can find the right file in seconds.

## 1. Apps & Responsibilities

| App | URL Prefix | Models / Helpers | Responsibility |
| --- | --- | --- | --- |
| **`config`** | `/api/` & root | `settings.py`, `urls.py`, `wsgi.py`, `asgi.py`, `schema.py`, `api_views.py` | Root Django config, optional Postgres/Redis setup, Public & Bearer-token JSON API, GraphQL |
| **`accounts`** | `/accounts/` & `/<username>/` | `CustomUser`, `OTP`, `FriendRequest`, `Notification`, `SiteSettings`, `TeamMember` | GitHub-only auth, QR login + device-aware scanner, 2FA, OTP reset, roles (`Super Admin → Admin → User`), live Admin theme & footer branding, Team Management, friends search, IP middleware |
| **`blog`** | `/` | `BlogPost`, `Comment`, `PostLike`, `SavedPost`, `templatetags/stegode_text.py` | Curved-text hero, minimal feed, search (`?q=`), Markdown/code blocks, `@mention` notifications, ranked `/contributors/` leaderboard |
| **`chat`** | `/chat/` | `Conversation`, `Message` | Container-free 1-to-1 messaging, 5 MB file/image attachments, Redis/cache online dot & typing indicator, read receipts (`✓`/`✓✓`), single-query inbox |
| **`hub`** | `/hub/` | `Repository`, `RepoFile`, `Issue`, `PullRequest`, `PRComment` | Public/private repos, file CRUD, PRs with `difflib` diff viewer, review comments & merge, issues & labels |
| **`meetings`** | `/meetings/` | `Meeting` | Meeting rooms, multi-user WebRTC signaling relay (`/meetings/<code>/signal/`), screen share, delete history |
| **`utils`** | — | `image_utils.py`, `encryption.py`, `rate_limit.py` | WebP image conversion, Fernet text encryption (`enc:` prefix), cache-based rate limiter |

## 2. Database & Cache Layer

- **Database (`config/settings.py`):**
  - If **`DATABASE_URL`** is set → **Neon PostgreSQL** (`django.db.backends.postgresql`, `psycopg[binary]`, `CONN_MAX_AGE=60`, SSL query params preserved).
  - Otherwise → local **SQLite** (`DATA_DIR/db.sqlite3`).
- **Cache & Real-Time Relay (`config/settings.py`):**
  - If **`REDIS_URL`** is set → **Upstash Redis** via Django 5.2's built-in `RedisCache` (`rediss://` TLS, `KEY_PREFIX='stegode'`).
  - Otherwise → **`LocMemCache`** (zero setup for local dev).
  - Stores: rate limits, QR login tokens, chat online/typing presence, WebRTC peer heartbeats & signal inboxes, landing stats, unread notification counts, and `SiteSettings`.

## 3. Frontend & Design System

- **Prebuilt Tailwind CSS (`static/css/tailwind.css`)**: Compiled from `tailwind.config.js` + `static/css/tailwind-input.css` via `npx tailwindcss@3 ... --minify` (tiny ~29.5 kB bundle, zero CDN warning).
- **Main site (`templates/base.html`)**: Seamless matte charcoal layout (`static/css/liquid-glass.css`), live `SiteSettings` overrides (`#sg-dynamic-theme`), **cursor-revealed outlined footer wordmark**, `Zeyada` logo, `Edu QLD Hand` accents, **Signal Type** animation, global **`Ctrl+K` Command Palette**, and Open Graph / Twitter share cards.
- **Avatars & Contributor Stats**: Live GitHub CDN avatars (`https://github.com/<username>.png`) with clean initial fallback everywhere (zero local `media/` avatar bloat); compact right-side **year commit heatmap** cached 30 min in `sessionStorage` on both `/accounts/profile/` and `/<username>/`.
- **Profile Badges**: **Super Admin** = white tick (`#f8fafc`), **Admin** = green tick (`#4ade80`), **User** = blue tick (`#60a5fa`), plus hexagonal `</>` contributor badge.
- **QR Scanner (`templates/accounts/qr_scan.html`)**: Auto-detects mobile (camera-first via native `BarcodeDetector` + `html5-qrcode` fallback) vs. desktop (paste-first).

## 4. Security, Performance & Access Control

- **Public vs. Private:** Guests can read public posts, public repos, public profiles (email/phone hidden), `/contributors/`, `/about/`, `/contact/`, and `/api/`. Private data and write actions require `@login_required` or `Bearer` token auth.
- **Encryption at Rest:** `CustomUser.set_totp_secret()` / `get_totp_secret()` encrypt 2FA secrets with Fernet (`utils/encryption.py`).
- **Rate Limiting & Sessions:** `utils/rate_limit.py` protects auth, 2FA, QR, OTP, and `/api/` endpoints. Cookies use `HttpOnly`, `SameSite=Lax`, and HTTPS/HSTS flags in production; `POST /accounts/sessions/logout-others/` revokes other active sessions in chunked batches.
- **Query & Asset Efficiency:** Single-query chat inbox (`Subquery` + `OuterRef` + `Count`), chunked session iteration (`.iterator(chunk_size=200)`), `GZipMiddleware`, 7-day WhiteNoise static caching, and polling paused when `document.hidden`.
- **Owner Protection:** `.github/CODEOWNERS` protects `accounts/`, `utils/encryption.py`, `config/`, `templates/admin/`, `.github/`, Docker/deploy files, `requirements.txt`, and `embarko.json`.

## 5. Testing, CI/CD & Deployment

- **Automated Tests:** `python manage.py test accounts hub blog` runs **13 tests** covering role hierarchy, public/private access, encryption, rate limiting, OTPs, Hub CRUD/privacy, XSS-safe Markdown, and `@mention` notifications.
- **`.github/workflows/ci.yml`:** Runs `manage.py check` and `makemigrations --check --dry-run` on every PR and push to `main`.
- **`.github/workflows/deploy-embarko.yml`:** Generates `embarko.json` from `secrets.EMBARKO_APP_ID`, collects static files, packages the app, and deploys to **https://stegode.embarko.app/** twice daily (`12:00 PM` & `6:00 PM IST`) using `secrets.EMBARKO_DEPLOY_TOKEN`.
- **`compose.yaml` & `Dockerfile`:** Local Docker Compose with live bind mount and production Gunicorn container image.
