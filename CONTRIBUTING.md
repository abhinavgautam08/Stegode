# Contributing to Stegode

Thank you for considering contributing to **Stegode**! Whether it's a bug fix, new feature, test, or documentation improvement, every contribution is welcome.

## Getting Started

1. **Fork** the repository on GitHub.
2. **Clone** your fork:
   ```bash
   git clone https://github.com/<your-username>/Stegode.git
   cd Stegode
   ```
3. **Create a branch** for your change:
   ```bash
   git checkout -b feat/your-feature-name
   ```
4. **Set up your Python environment**:
   ```bash
   python3.12 -m venv venv
   source venv/bin/activate   # Windows: .\venv\Scripts\activate
   pip install -r requirements.txt
   cp .env.example .env
   python manage.py migrate
   python manage.py runserver
   ```

## Before Opening a Pull Request

Please run these checks locally:

```bash
SECRET_KEY=ci-placeholder python manage.py check
SECRET_KEY=ci-placeholder python manage.py makemigrations --check --dry-run
```

Make sure:
- Never commit `.env`, API keys, tokens, `db.sqlite3`, `venv/`, or `staticfiles/`.
- Keep changes focused on a single issue or feature.
- Reuse the Liquid Glass CSS classes (`.lg-surface`, `.lg-btn`, `.lg-input`, `.lg-badge`, `.lg-lens`) from `static/css/liquid-glass.css` for consistent UI (no heavy color gradients).
- Test both desktop and mobile layouts for UI changes.

## Opening a Pull Request

1. Push your branch to your fork.
2. Open a Pull Request against `main` using the PR template.
3. Link any related issue (`Closes #123`).
4. Wait for the **CI check** workflow to pass.

## Finding Something to Work On

- New to the codebase? Read [ARCHITECTURE.md](ARCHITECTURE.md) first (2-minute overview of every app, URL prefix, and template folder).
- Look for issues labeled **`good first issue`** or **`help wanted`** in the [Issues tab](https://github.com/abhinavgautam08/Stegode/issues).

### Protected Files (Owner Approval Required)

To keep Stegode safe for everyone, please **do not edit** these areas unless the maintainer asked you to. Pull requests touching them require owner review (enforced via `.github/CODEOWNERS`):

- **Auth & security:** `accounts/`, `utils/encryption.py`, `blog_project/settings.py`, `blog_project/urls.py`
- **Admin panel:** `templates/admin/`, `static/css/admin-northern-lights.css`
- **Deployment & config:** `.github/`, `.gitignore`, `Dockerfile`, `compose.yaml`, `start.sh`, `Procfile`, `requirements.txt`, `runtime.txt`, `embarko.json`

Feel free to improve features, UI, docs, and tests in `blog/`, `chat/`, `hub/`, `meetings/`, `templates/`, and `static/`.

### Where to Look for Common Tasks

| Task | Files |
| --- | --- |
| Edit main site theme / glass styles | `static/css/liquid-glass.css`, `templates/base.html` |
| Edit Django Admin theme / dashboard | `static/css/admin-northern-lights.css`, `templates/admin/` |
| Add a social/blog feature | `blog/models.py`, `blog/views.py`, `blog/urls.py`, `templates/blog/` |
| Add a messaging feature | `chat/models.py`, `chat/views.py`, `templates/chat/` |
| Add a Developer Hub feature | `hub/models.py`, `hub/views.py`, `templates/hub/` |
| Add a Video Meetings feature | `meetings/models.py`, `meetings/views.py`, `templates/meetings/` |
| Add tests | `<app>/tests.py` (see `utils/tests.py` for an example) |

By contributing, you agree that your contributions will be licensed under the [MIT License](LICENSE).
