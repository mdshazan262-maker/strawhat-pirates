# Strawhat Pirates — Final Deployment Overview

## What is included

- **Public website** (`/`): circular silver/chrome logo, centered obsidian-glass welcome screen, intro stepper (Welcome → About Our Team → About Our Services → Portfolio), bottom dock unlocked after Portfolio, responsive 320–1920px layout, safe-area padding, reduced-motion support.
- **First-visit login gate**: the first visit to Welcome requires sign-in before continuing. Google sign-in or email + password is accepted. After sign-in the gate stays dismissed for later visits.
- **Three-dot header menu** (returning visitors): Admin dashboard, My account, Add new account, Sign out / Admin sign in, Replay intro. The direct login link is not shown in the header or footer.
- **Admin CMS** (`/admin`): site identity, team content, services, packages, projects, portfolio categories, media, technologies, testimonials, inquiries, platforms/OAuth, revisions, activity log, backups, account, administrators.
- **Authentication**: scrypt password hashing, short-lived JWT access token in memory, rotating HttpOnly refresh cookie (`sp_refresh_token`), silent refresh, logout revocation, rate limiting, CORS/origin checks, RBAC admin guard.
- **Continue with Google**:
  - Same themed sign-in screens at `/admin/login`, `/admin/login?add=1`, `/auth/google/callback`, and the Welcome gate.
  - New Google users set their own password (min 10 chars) on the callback screen; afterwards they can sign in with email + password or Google.
  - Existing admin emails are linked automatically after a verified Google sign-in.
  - Google state + one-time tickets are stored hashed server-side and expire after 10 minutes.

## Google OAuth configuration

Add these to `.env` (see `.env.example`):

```env
GOOGLE_CLIENT_ID=...
GOOGLE_CLIENT_SECRET=...
GOOGLE_REDIRECT_URI=https://your-domain.example/api/v1/auth/google/callback
GOOGLE_SIGNUP_ENABLED=true
# Optional restrictions:
# GOOGLE_ALLOWED_EMAILS=owner@example.com
# GOOGLE_ALLOWED_DOMAINS=example.com
```

In Google Cloud Console create an **OAuth 2.0 Web application** and add the exact redirect URI above. Until `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` are filled, clicking **Continue with Google** returns a clear "not configured" message; email/password login still works.

## Verification status

- Backend: **50/50 pytest passed** (includes Google OAuth happy path, password setup, later email/password login, account linking, state CSRF check, allowlist/signup toggle).
- Frontend: `tsc --noEmit` passed and production `vite build` passed.
- Live browser verification (local dev):
  - First-visit Welcome gate shows login + Continue with Google.
  - Email/password login dismisses gate, shows three-dot menu, and "Add new account" signs out then opens `/admin/login?add=1`.
  - Google callback set-password page renders in the same theme, saves the password, and navigates to `/admin`.
  - Circular logo (720×720 RGBA circle) is served at `/logo.png`.

## Current local services

- Public website: `http://127.0.0.1:5173/`
- Admin login: `http://127.0.0.1:5173/admin/login`
- Backend API: `http://127.0.0.1:8000`
- Existing local admin accounts (development only): password `Strawhat@2026!` for `mdshazan464@gmail.com`, `kunalthakur7523@gmail.com`, `admin1@strawhatpirates.example`, `admin2@strawhatpirates.example`.

## Vercel + backend host deployment

See [`VERCEL_DEPLOY.md`](VERCEL_DEPLOY.md) for the recommended setup: frontend on Vercel, Flask backend on Render/Railway/VPS with a persistent disk for SQLite and uploads, proxied through `frontend/vercel.json` rewrites.

## Production deployment (Docker)

On a host with Docker/Docker Compose:

```bash
cd /path/to/nexus-ai
cp .env.example .env   # set real secrets, domain URLs, CORS and Google OAuth values
docker compose up -d --build
```

- Frontend (Nginx): port `8080` → `/`
- Backend (Flask): port `8000` → `/api`
- Persistent data volume: `strawhat-data`

Notes:
- Docker is **not installed in this Android development environment**, so the container deployment could not be executed here. The repo is ready for `docker compose up -d --build` on a Docker host.
- Change `SECRET_KEY`, `ENCRYPTION_KEY`, default admin password, `COOKIE_SECURE=true`, `PUBLIC_SITE_URL`, `PUBLIC_API_URL`, and `CORS_ORIGINS` before production use.
