# Security Policy

Keeping **Stegode** and its users safe is a top priority. Thank you for helping us protect the project through responsible disclosure.

## Reporting a Vulnerability

Please **do not** report security vulnerabilities in a public GitHub issue, discussion, or pull request.

Instead, report them privately using one of these options:

- **GitHub Private Vulnerability Reporting (Preferred):** [Report a vulnerability](https://github.com/abhinavgautam08/Stegode/security/advisories/new)
- **Private Contact:** Reach out directly to `@abhinavgautam08` via GitHub or the in-app Contact page on Stegode

When submitting a report, please include:

- A short summary of the issue and where it occurs
- Steps to reproduce (or a minimal proof of concept)
- The potential impact on users or data
- Any suggested fix, if you have one

## Vulnerability Disclosure Policy

Handling security issues responsibly helps keep everyone safe while a fix is built:

1. The maintainer (`@abhinavgautam08`) will acknowledge your report, investigate, and prepare a fix in a private branch or advisory.
2. Once the fix is merged and deployed, we will note the resolution in release/commit details (including any relevant GHSA or CVE identifier when applicable).
3. After users have had time to update, we will publish the advisory details publicly and credit the reporter (unless you prefer to stay anonymous).

## Scope & Protected Files

Core authentication, encryption, admin, and deployment files are protected via [.github/CODEOWNERS](.github/CODEOWNERS) and require owner approval for every change:

- `accounts/`, `utils/encryption.py`, `config/settings.py`, `config/urls.py`
- `templates/admin/`, `static/css/admin-northern-lights.css`
- `.github/`, `Dockerfile`, `compose.yaml`, `start.sh`, `Procfile`, `requirements.txt`, `.gitignore`

Never commit real secrets (`.env`, API keys, OAuth secrets, or `embarko.json`) in any pull request or bug report.
