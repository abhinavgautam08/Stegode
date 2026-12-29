# Architecture Overview

A quick map for contributors so you can find the right file in seconds.

## 1. Apps & Responsibilities

| App | URL Prefix | Models | Responsibility |
| --- | --- | --- | --- |
| **`accounts`** | `/accounts/` & `/<username>/` | `CustomUser`, `OTP`, `FriendRequest`, `Notification` | Auth, profiles, friend requests, notifications, TOTP 2FA, IP tracking middleware |
| **`blog`** | `/` | `BlogPost`, `Comment`, `PostLike`, `SavedPost` | Landing page, logged-in feed, search (`?q=`), posts CRUD, likes, bookmarks, comments |
| **`chat`** | `/chat/` | `Conversation`, `Message` | 1-to-1 messaging inbox, AJAX send, 4-second JSON polling API |
| **`hub`** | `/hub/` | `Repository`, `RepoFile`, `Issue` | Code repositories, file browser/editor, inline `README.md`, issues & labels |
| **`meetings`** | `/meetings/` | `Meeting` | Meeting room codes, scheduling, browser camera/mic/screen-share preview |
| **`utils`** | — | — | Automatic WebP image conversion (`image_utils.py`) & `WebPConversionTestCase` |
| **`blog_project`** | — | — | `settings.py`, root `urls.py`, `wsgi.py`, `asgi.py`, GraphQL `schema.py` |

## 2. Templates & UI Design Systems

- **Main site (`templates/base.html`)**: Uses Tailwind CSS + Bootstrap Icons + custom **Liquid Glass** tokens in `static/css/liquid-glass.css` (solid translucent surfaces over a dimmed cyan dot-grid background).
- **Django Admin (`templates/admin/`)**: Uses the **Northern Lights** dark OKLCH theme in `static/css/admin-northern-lights.css` and a custom SaaS dashboard in `templates/admin/index.html`.
- **Guest vs. Logged-in `/` (`templates/blog/home.html`)**:
  - Guests see the full landing page (Hero, Stats, 4 Pillars, Roadmap, How It Works, Latest Posts, FAQ, CTA).
  - Logged-in users see only the **Latest Posts** feed + floating **My Posts** / **Create Post** buttons.

## 3. Performance & Security

- **Compression & Caching:** `GZipMiddleware` + Django `LocMemCache` (`blog_project/settings.py`).
- **IP Geolocation:** `accounts/middleware.py` skips private/loopback IPs and caches public lookups for 24h.
- **Queries:** `select_related` and `set()`-based lookups prevent N+1 queries on `home`, `post_detail`, and user search.
- **Images:** Uploaded avatars and post images auto-convert to WebP via Pillow (`utils/image_utils.py`).
- **Password UX:** Global show/hide eye toggle is attached automatically to every `input[type="password"]` in `templates/base.html`.

## 4. CI/CD & Deployment

- **`.github/workflows/ci.yml`**: Runs `manage.py check` and `makemigrations --check --dry-run` on every PR and push to `main`.
- **`.github/workflows/deploy-embarko.yml`**: Collects static files (`staticfiles/`), packages the app, and deploys automatically to **https://stegode.embarko.app/** using the `EMBARKO_DEPLOY_TOKEN` repository secret.
- **`start.sh` & `Procfile`**: Handles `DATA_DIR` SQLite setup, runs migrations safely, and starts Gunicorn on `$PORT`.
- **`Dockerfile`**: Ready for standard container hosting on Render, Railway, Fly.io, or a VPS.
