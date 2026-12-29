# Architecture Overview

A quick map for contributors so you can find the right file in seconds.

## 1. Apps & Responsibilities

| App | URL Prefix | Models / Helpers | Responsibility |
| --- | --- | --- | --- |
| **`config`** | — | `settings.py`, `urls.py`, `wsgi.py`, `asgi.py`, `schema.py` | Root Django config, security headers, static/media routing, GraphQL |
| **`accounts`** | `/accounts/` & `/<username>/` | `CustomUser`, `OTP`, `FriendRequest`, `Notification`, `SiteSettings` | Auth, GitHub OAuth, QR login, OTP password reset, 2FA, session logout, roles (`Super Admin → Admin → User`), live Admin theme/social links, IP middleware |
| **`blog`** | `/` | `BlogPost`, `Comment`, `PostLike`, `SavedPost`, `templatetags/stegode_text.py` | Landing page, logged-in feed, search (`?q=`), Markdown/code blocks, `@mention` notifications, likes, bookmarks, ranked `/contributors/` page |
| **`chat`** | `/chat/` | `Conversation`, `Message` | 1-to-1 messaging, 5 MB file/image attachments, online dot & typing indicator (`LocMemCache`), read receipts (`✓`/`✓✓`), 4s polling |
| **`hub`** | `/hub/` | `Repository`, `RepoFile`, `Issue` | Public/private repos, full file CRUD (`create`/`edit`/`delete`), README previews, issues & labels |
| **`meetings`** | `/meetings/` | `Meeting` | Meeting room codes, scheduling, browser camera/mic/screen-share preview |
| **`utils`** | — | `image_utils.py`, `encryption.py`, `rate_limit.py` | WebP image conversion, Fernet text encryption (`enc:` prefix), cache-based rate limiter |

## 2. Frontend & Design System

- **Prebuilt Tailwind CSS (`static/css/tailwind.css`)**: Compiled from `tailwind.config.js` + `static/css/tailwind-input.css` via `npx tailwindcss@3 ... --minify` (no CDN warning, fast page loads).
- **Main site (`templates/base.html`)**: Matte charcoal & warm orange styling (`static/css/liquid-glass.css`), live `SiteSettings` CSS overrides (`#sg-dynamic-theme`), `Zeyada` logo, `Edu QLD Hand` accents, blueprint frame lines (`.sg-frame-band`), **Signal Type** animation, global **`Ctrl+K` Command Palette**, and dynamic favicon.
- **Django Admin (`templates/admin/`)**: Matte charcoal login (with QR Login link), compact dashboard, and singleton `SiteSettings` form for **Super Admins** only.
- **Profile Badges**: **Super Admin** = white tick (`#f8fafc`), **Admin** = green tick (`#4ade80`), **User** = blue tick (`#60a5fa`), plus hexagonal `</>` GitHub contributor badge.

## 3. Security, Privacy & Performance

- **Auth Lockdown**: `post_detail`, all `hub/*` views, `user_profile_by_username`, `chat/*`, and `meetings/*` require `@login_required`; guest `/?q=` search never exposes member records.
- **Encryption at Rest**: `CustomUser.set_totp_secret()` / `get_totp_secret()` encrypt 2FA secrets with Fernet (`utils/encryption.py`), keeping backward compatibility for older plain-text values.
- **OTP & Rate Limiting**: `OTP.generate_otp()` uses `secrets.choice`; `utils/rate_limit.py` throttles login, 2FA, QR login, OTP resend, and password reset using `LocMemCache`.
- **Sessions & Cookies**: `HttpOnly`, `SameSite=Lax`, 7-day expiry, production HTTPS/HSTS flags, plus `POST /accounts/sessions/logout-others/` to revoke other devices.
- **Performance on Embarko**: `GZipMiddleware`, `WhiteNoise` 7-day caching, `LocMemCache` for landing stats / unread counts / chat presence / rate limits, single-worker low-RAM Gunicorn (`start.sh`), and polling paused when `document.hidden`.
- **Owner Protection**: `.github/CODEOWNERS` protects `accounts/`, `utils/encryption.py`, `config/`, `templates/admin/`, `.github/`, Docker/deploy files, `requirements.txt`, and `embarko.json`.

## 4. Testing, CI/CD & Deployment

- **Automated Tests**: `python manage.py test accounts hub blog` runs **13 tests** covering role hierarchy, auth lockdown, encryption, rate limiting, OTPs, Hub CRUD/privacy, XSS-safe Markdown, and `@mention` notifications.
- **`.github/workflows/ci.yml`**: Runs `manage.py check` and `makemigrations --check --dry-run` on every PR and push to `main`.
- **`.github/workflows/deploy-embarko.yml`**: Builds `embarko.json` from `secrets.EMBARKO_APP_ID`, collects static files, packages the app, and deploys to **https://stegode.embarko.app/** using `secrets.EMBARKO_DEPLOY_TOKEN` (scheduled 4×/day IST + manual trigger).
- **`compose.yaml` & `Dockerfile`**: Local Docker Compose with live code bind mount (`runserver`) and production container image (`gunicorn config.wsgi:application`).
