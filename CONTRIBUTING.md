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

Look for issues labeled **`good first issue`** or **`help wanted`** in the [Issues tab](https://github.com/abhinavgautam08/Stegode/issues).

By contributing, you agree that your contributions will be licensed under the [MIT License](LICENSE).
