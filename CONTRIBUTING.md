# Contributing to Stegode

Thank you for taking the time to contribute to **Stegode**! Whether you are fixing a bug, improving the UI, adding tests, or polishing docs, your help is genuinely appreciated.

New to the project? Start with [README.md](README.md) and our quick [ARCHITECTURE.md](ARCHITECTURE.md) map so you can find the right files in seconds.

## Before You Start

- **Small fixes** (typos, styling tweaks, obvious bugs) can go straight to a pull request.
- **Larger features or refactors**: open an issue first so we can agree on the approach before you spend time coding.
- **AI-assisted PRs**: totally fine, as long as you understand the change, keep it minimal, and test it locally before opening the PR.
- **Security issues**: never post vulnerabilities in public issues or pull requests. Contact `@abhinavgautam08` privately first (see [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)).

## Creating an Issue

When opening an issue, please include:

1. **Title**: A short, clear summary of the bug or feature.
2. **Description**: Context explaining what you want to fix or add (screenshots help for UI issues).
3. **Steps to Reproduce** *(for bugs)*: Exact steps someone else can follow to see the problem.
4. **Expected vs. Actual Behavior**: What should happen versus what currently happens.
5. **Labels**: Pick matching labels when available (e.g., `bug`, `enhancement`, `good first issue`, `documentation`).

## Local Setup

You can run Stegode locally with either Python or Docker Compose:

```bash
# Option 1: Docker Compose (recommended)
docker compose up --build

# Option 2: Local Python venv
python3.12 -m venv venv
source venv/bin/activate   # Windows: .\venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py runserver
```

## Workflow

1. **Fork** [abhinavgautam08/Stegode](https://github.com/abhinavgautam08/Stegode) on GitHub and clone your fork:
   ```bash
   git clone https://github.com/<your-username>/Stegode.git
   cd Stegode
   git remote add upstream https://github.com/abhinavgautam08/Stegode.git
   ```
2. **Create a branch** from the latest `main`:
   ```bash
   git fetch upstream
   git switch -c feat/your-short-topic upstream/main
   ```
3. **Make focused, easy-to-read changes** — keep one fix or feature per PR so reviews stay fast.
4. **Run the checks** listed in [What to Check Before Pushing](#what-to-check-before-pushing).
5. **Push to your fork** and open a pull request against `main`.
6. **Keep your branch up to date** with rebase when needed:
   ```bash
   git fetch upstream
   git rebase upstream/main
   git push --force-with-lease
   ```

## Commit Message Style

Keep commit messages short, clear, and written in plain English:

```text
<short summary in imperative mood>

Optional extra context explaining why this change was made.
```

Examples:
- `Fix empty search heading on home feed`
- `Add unit tests for Hub file deletion`
- `Improve mobile spacing on meeting room controls`

## Protected Files (Owner Approval Required)

To keep authentication, encryption, admin access, and deployments safe for everyone, please **do not modify** these files unless a maintainer specifically asked you to. Pull requests touching them require owner approval via [.github/CODEOWNERS](.github/CODEOWNERS):

- **Auth, security & core config:** `accounts/`, `utils/encryption.py`, `config/settings.py`, `config/urls.py`
- **Admin panel:** `templates/admin/`, `static/css/admin-northern-lights.css`
- **Deployment & secrets config:** `.github/`, `.gitignore`, `Dockerfile`, `compose.yaml`, `start.sh`, `Procfile`, `requirements.txt`, `runtime.txt`, `embarko.json`

### Open Areas Great for Contributors

| Area | Files |
| --- | --- |
| Blog & social feed | `blog/`, `templates/blog/` |
| Direct messaging | `chat/`, `templates/chat/` |
| Developer Hub (repos, files, issues) | `hub/`, `templates/hub/` |
| Video meetings | `meetings/`, `templates/meetings/` |
| Main site styles & Tailwind | `static/css/liquid-glass.css`, `templates/base.html` |
| Tests & docs | `<app>/tests.py`, `README.md`, `ARCHITECTURE.md` |

## What to Check Before Pushing

Run these checks locally before opening a pull request:

| Check | Command |
| --- | --- |
| Django system check | `SECRET_KEY=ci-placeholder python manage.py check` |
| Missing migrations check | `SECRET_KEY=ci-placeholder python manage.py makemigrations --check --dry-run` |
| Run tests | `SECRET_KEY=ci-placeholder python manage.py test` |
| Rebuild Tailwind CSS *(if you added new utility classes)* | `npx tailwindcss@3 -i static/css/tailwind-input.css -o static/css/tailwind.css --minify` |

## Pull Request Checklist

- [ ] Django `check` and `makemigrations --check --dry-run` pass locally.
- [ ] Changes are focused on a single issue or feature (linked with `Closes #<issue>`).
- [ ] Code is beginner-friendly with clear, plain-English comments where helpful.
- [ ] No secrets, `.env`, `db.sqlite3`, `embarko.json`, `venv/`, or `staticfiles/` are committed.
- [ ] UI changes were checked on both desktop and mobile (include screenshots if visual).
- [ ] Protected files listed in `.github/CODEOWNERS` were not modified unexpectedly.

## Code Review

A maintainer reviews every pull request. Keep feedback respectful, ask questions freely, and push small follow-up fixes to the same branch so CI re-runs automatically.

## Asking for Help

Have a question or stuck setting something up? Open an issue or browse the **`good first issue`** label in the [Issues tab](https://github.com/abhinavgautam08/Stegode/issues).

By contributing, you agree that your contributions will be licensed under the [MIT License](LICENSE). Thank you for helping build Stegode!
