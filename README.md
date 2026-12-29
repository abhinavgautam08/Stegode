<p align="center">
  <img src="static/img/stegode-banner.svg" alt="Stegode — Social, Code, Chat &amp; Meetings" width="100%">
</p>

<p align="center">
  <strong>Build, share &amp; meet — connected in one lightweight workspace.</strong>
</p>

<p align="center">
  <a href="https://stegode.embarko.app/">Live Preview</a> ·
  <a href="https://github.com/abhinavgautam08/Stegode/issues">Good First Issues</a> ·
  <a href="CONTRIBUTING.md">Contributing</a> ·
  <a href="ARCHITECTURE.md">Architecture</a> ·
  <a href="LICENSE">MIT License</a>
</p>

---

Stegode is an open-source, unified social, developer collaboration, direct messaging, and video meeting platform built with **Django 5.2** and styled with a crisp **matte charcoal (`#111115`) & warm orange (`#fb923c`)** design system, architectural blueprint frame lines, and brushed metallic hairline dividers.

## Vision & Status

| Pillar | Status | Highlights |
| --- | --- | --- |
| **Social Networking** | Live | Profiles (`/<username>/`), friends, posts, compact 2-column post & comment view, likes, saved bookmarks, notifications |
| **Messaging / Chat** | Live | 1-to-1 inbox, unread counts, instant AJAX messaging, 4s live polling |
| **Developer Hub** | Live | Repositories (public/private), code file browser & editor, README previews, issues & labels |
| **Video Meetings** | Live | Meeting rooms with unique codes, scheduling, camera/mic/screen-share preview, copy invite link |
| **Media & Realtime** | Roadmap | Stories, short videos/reels, group chat, Git/PR integration, multi-user WebRTC signaling (Channels + Redis) |

---

## Key Features Live Today

- **Unified Design System**
  - Matte charcoal canvas (`#111115` / `#16171d`), warm orange accents (`#fb923c` / `#f97316`), sharp `6px–8px` radii, and brushed metallic hairlines
  - Arched doorway landing hero with 5 drifting vertical module columns and a one-shot white-metal → orange-metal transition
  - Alternating 2-column **Features** rows with realistic monospace mockups
  - Signature **`Zeyada`** brand logo + **`Edu QLD Hand`** heading accents across every page
  - Open, container-free layouts for the sticky header, forms, lists, empty states, and minimal signed-in footer (full footer with overlaid **Stegode** wordmark for guests)
  - Context-aware **header search bar** (`Ctrl + K`): searches **Posts/Users** globally, **Repos** on `/hub/`, joins **Room Code** on `/meetings/`, and checks **GitHub username** on `/contributors/`
- **Authentication & Security**
  - Registration & login with Django's custom `CustomUser` model and password show/hide eye toggle
  - Real forgot-password page (`/accounts/forgot-password/`) with `CustomPasswordResetForm` and safe non-enumerating confirmation
  - Optional TOTP two-factor authentication (2FA) with QR code setup (`/accounts/securityauth/`)
  - PBKDF2 password hashing, CSRF protection, and account change cooldowns
- **Open-Source Contributors Page**
  - Live GitHub contributor avatars & count next to the navbar GitHub icon
  - Dedicated searchable **`/contributors/`** page (cached 30 min in `sessionStorage`)
- **Blog & Media**
  - Create, edit, and delete blog posts with public/private visibility, likes, saves, and comment controls
  - Compact 4-column flat feed cards and side-by-side 2-column post & comments view
  - Automatic WebP image conversion via Pillow (`utils/image_utils.py`)
- **Modern Django Admin**
  - Custom compact, high-contrast **matte charcoal & orange** dashboard at `/admin/` with single-viewport `100vh` layout, orange halftone SVG wave chart, `Zeyada` branding, and matching inner changelist/form pages
  - Admin-protected GraphQL endpoint (`graphene-django`) at `/ql`

---

## Tech Stack

- **Backend:** Python 3.12, Django 5.2.4, Gunicorn, WhiteNoise
- **Database & Cache:** SQLite (configurable via `DATA_DIR`), Django `LocMemCache`
- **Frontend:** Django Templates, Tailwind CSS, Bootstrap Icons, Google Fonts (`Zeyada`, `Edu QLD Hand`), custom CSS (`static/css/liquid-glass.css`)
- **Security & Utilities:** `pyotp`, `qrcode`, `Pillow` (WebP), `django-ipware`, `python-dotenv`, `graphene-django`

---

## Quick Route Map

| Route | What It Shows |
| --- | --- |
| `/` | Arched drifting hero & alternating features (guests) or clean feed (logged in) |
| `/about/` · `/contact/` | About page and contact form |
| `/contributors/` | Searchable GitHub contributors directory |
| `/post/<slug>/` | Compact 2-column post & comments view |
| `/saved/` · `/my-posts/` | Bookmarked posts and author post manager |
| `/accounts/login/` · `/accounts/register/` | Auth with show/hide password toggle |
| `/accounts/forgot-password/` | Password reset request page |
| `/accounts/profile/` · `/<username>/` | Personal profile (with icon-only actions & 2FA modal) and public profile |
| `/accounts/my-friends/` · `/accounts/friend-requests/` | Friends list and Received/Sent request tabs |
| `/accounts/notifications/` | Real notifications feed with unread indicator |
| `/chat/` | 1-to-1 Messaging inbox with live polling |
| `/hub/` | Developer Hub (header search switches to **Repos**) |
| `/meetings/` | Video Meetings (header input switches to **Code**) |
| `/admin/` | Modern matte charcoal & orange **Stegode Admin** |
| `/ql` | Admin-only GraphQL explorer |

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

## Deployment & Auto-Deploy

The repo includes `Procfile`, `start.sh`, `runtime.txt`, `Dockerfile`, `.dockerignore`, and `WhiteNoise` static file configuration:

- **Embarko Auto-Deploy (`.github/workflows/deploy-embarko.yml`):** Scheduled **4 times daily** to stay safely inside Embarko's 5/day free-plan limit (`4:00 AM`, `12:00 PM`, `6:00 PM`, `10:00 PM IST` / `22:30`, `06:30`, `12:30`, `16:30 UTC`), plus manual `workflow_dispatch`.
- **PR Checks (`.github/workflows/ci.yml`):** Runs `manage.py check` and `makemigrations --check --dry-run` on every push and pull request.
- **Docker:** Build with `docker build -t stegode .` and run with `-p 8000:8000`.

---

## Contributing

Contributions are welcome! Please read [CONTRIBUTING.md](CONTRIBUTING.md) and our [Code of Conduct](CODE_OF_CONDUCT.md) before opening a pull request. Check issues labeled **`good first issue`** or **`help wanted`** to get started.

## Contributors

Thank you to everyone contributing to Stegode! This badge updates automatically from GitHub:

<a href="https://github.com/abhinavgautam08/Stegode/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=abhinavgautam08/Stegode" alt="Stegode Contributors" />
</a>

## License

This project is licensed under the [MIT License](LICENSE).
