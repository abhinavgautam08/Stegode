# Stegode

**Code, Share, Connect & Meet — All in One Place.**

Stegode is a unified social, developer collaboration, media sharing, and video meeting platform built with Django and styled with a lightweight Liquid Glass design system (`--lg-*` tokens) over a dark cyan dot-grid background.

- **Live Preview:** https://stegode.embarko.app/
- **Repository:** https://github.com/abhinavgautam08/Stegode

---

## Vision & Status

| Pillar | Status | Highlights |
| --- | --- | --- |
| **Social Networking** | Live | Profiles (`/<username>/`), friends, posts, comments, likes, saved bookmarks, share links, notifications |
| **Messaging / Chat** | Live | 1-to-1 inbox, unread counts, instant AJAX messaging, 4s live polling |
| **Developer Hub** | Live | Repositories (public/private), code file browser & editor, README previews, issues & labels |
| **Video Meetings** | Live | Meeting rooms with unique codes, scheduling, camera/mic/screen-share preview, copy invite link |
| **Media & Realtime** | Roadmap | Stories, short videos/reels, group chat, Git/PR integration, multi-user WebRTC signaling (Channels + Redis) |

---

## Key Features Live Today

- **Authentication & Security**
  - Registration & login with Django's custom `CustomUser` model
  - Email OTP verification & password reset flow
  - Optional TOTP two-factor authentication (2FA) with QR code setup (`/accounts/securityauth/`)
  - PBKDF2 password hashing, CSRF protection, and account change cooldowns
- **Social & Profiles**
  - Public profiles at `/<username>/` with avatar, phone privacy toggle, and recent posts
  - Full friend system: send, cancel, accept, reject, and remove friends
  - Tabbed Friend Requests page (`/accounts/friend-requests/`) with Liquid Glass segmented controls
- **Blog & Media**
  - Create, edit, and delete blog posts with public/private visibility and comment controls
  - Automatic WebP image conversion via Pillow (`utils/image_utils.py`)
  - Compact 2-column forms designed to fit on one screen without excessive scrolling
- **Search & Performance**
  - Instant search (`Ctrl + K`) across posts and users with `select_related` and `set()`-based lookups (no N+1 loops)
  - `GZipMiddleware` compression + `LocMemCache` for landing stats and IP geolocation caching
  - Private/loopback IPs skipped in `IPTrackingMiddleware` for fast local responses
- **Admin & API**
  - Customized Django Admin panel (`django-admin-interface`) at `/admin/`
  - Admin-protected GraphQL endpoint (`graphene-django`) at `/ql`
- **UI & Accessibility**
  - Lightweight Glisse-inspired Liquid Glass design system (`static/css/liquid-glass.css`)
  - Clear see-through hero glass surface on the guest landing page
  - Clean, distraction-free logged-in home feed with floating **My Posts** and **Create Post** buttons
  - Full mobile responsiveness plus `prefers-reduced-transparency`, `prefers-contrast: more`, and `prefers-reduced-motion` support

---

## Tech Stack

- **Backend:** Python 3.12, Django 5.2.4, Gunicorn, WhiteNoise
- **Database & Cache:** SQLite (configurable via `DATA_DIR`), Django `LocMemCache`
- **Frontend:** Django Templates, Tailwind CSS, Bootstrap Icons, custom Liquid Glass CSS (`static/css/liquid-glass.css`)
- **Security & Utilities:** `pyotp`, `qrcode`, `Pillow` (WebP), `django-ipware`, `python-dotenv`, `graphene-django`

---

## Quick Route Map

| Route | What It Shows |
| --- | --- |
| `/` | Full landing page (guests) or clean community feed (logged in) |
| `/about/` · `/contact/` | About page and contact form |
| `/saved/` | Bookmarked posts |
| `/accounts/login/` · `/accounts/register/` | Auth with show/hide password toggle |
| `/accounts/profile/` · `/<username>/` | Personal profile (with 2FA modal) and public profile |
| `/accounts/my-friends/` · `/accounts/friend-requests/` | Friends list and Received/Sent request tabs |
| `/accounts/notifications/` | Real notifications feed with unread badge |
| `/chat/` | 1-to-1 Messaging inbox with live polling |
| `/hub/` | Developer Hub (repositories, code files, issues) |
| `/meetings/` | Video Meetings (create, schedule, join codes, camera/screen preview) |
| `/admin/` | Modern Northern Lights **Stegode Admin** dashboard |
| `/ql` | Admin-only GraphQL explorer |

## Project Structure

```text
Stegode/
├── accounts/                        # CustomUser, OTP, TOTP 2FA, FriendRequest, Notification, middleware
├── blog/                            # BlogPost, Comment, PostLike, SavedPost, feed, search, signals
├── chat/                            # Conversation, Message, 1-to-1 inbox & polling API
├── hub/                             # Repository, RepoFile, Issue (Developer Hub)
├── meetings/                        # Meeting rooms, join codes & scheduling
├── blog_project/                    # Settings, root URLs, WSGI/ASGI, GraphQL schema
├── static/css/
│   ├── liquid-glass.css             # Main site Liquid Glass design system (--lg-* tokens)
│   └── admin-northern-lights.css    # Django Admin Northern Lights OKLCH theme
├── templates/
│   ├── base.html                    # Navbar, footer, search shortcut (Ctrl+K), password eye toggle
│   ├── admin/                       # Custom modern Northern Lights admin dashboard
│   ├── accounts/ · blog/            # Auth, profiles, posts, saved, notifications
│   ├── chat/ · hub/ · meetings/     # Messaging, Developer Hub & Video Meetings UI
├── utils/                           # WebP image conversion utility & tests
├── .github/
│   ├── ISSUE_TEMPLATE/ · PULL_REQUEST_TEMPLATE.md
│   └── workflows/                   # ci.yml (PR checks) & deploy-embarko.yml (auto-deploy)
├── ARCHITECTURE.md                  # Quick map for contributors
├── CONTRIBUTING.md                  # Setup & PR guide
├── CODE_OF_CONDUCT.md               # Community rules
├── LICENSE                          # MIT License
├── Procfile · start.sh · Dockerfile # Deployment configuration
├── .env.example                     # Safe environment variables template
└── requirements.txt                 # Python dependencies
```

---

## Local Setup

1. **Clone the repository:**
   ```bash
   git clone https://github.com/abhinavgautam08/Stegode.git
   cd Stegode
   ```

2. **Create and activate a virtual environment:**
   ```bash
   python3.12 -m venv venv
   source venv/bin/activate   # On Windows: .\venv\Scripts\activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables:**
   Copy `.env.example` to `.env` and fill in your values:
   ```bash
   cp .env.example .env
   ```

5. **Run migrations & start the server:**
   ```bash
   python manage.py migrate
   python manage.py createsuperuser
   python manage.py runserver
   ```

6. Open **http://127.0.0.1:8000/**

---

## Deployment

The repo includes `Procfile`, `start.sh`, `runtime.txt`, `Dockerfile`, `.dockerignore`, and `WhiteNoise` static file configuration:

- **Embarko / Railpack / PaaS:** Set `SECRET_KEY`, `DEBUG=False`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, and optional `DATA_DIR` for persistent SQLite storage.
- **Docker:** Build with `docker build -t stegode .` and run with `-p 8000:8000`.
- **Pre-collected Static Files:** On hosts with a read-only `/app` filesystem, run `python manage.py collectstatic --noinput` before uploading.

---

## Contributing

Contributions are welcome! Please read [CONTRIBUTING.md](CONTRIBUTING.md) and our [Code of Conduct](CODE_OF_CONDUCT.md) before opening a pull request. Check issues labeled **`good first issue`** or **`help wanted`** to get started.

## License

This project is licensed under the [MIT License](LICENSE).
