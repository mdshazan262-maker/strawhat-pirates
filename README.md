# Strawhat Pirates — Website + Private Portfolio CMS

This repository contains:

- `backend/` — Flask API with SQLite storage, uploads, authentication, revisions, backups, and GitHub OAuth support.
- `frontend/` — React 19 + Vite + TypeScript public site and admin CMS.
- `docker-compose.yml` — production-style deployment with Nginx.
- `RENDER_DEPLOY.md` — complete Render-only deployment guide (backend Web Service + frontend Static Site; free demo vs paid persistent disk).
- `FREE_DEPLOY.md` — free deployment guide (Railway Free backend + Vercel Hobby frontend).
- `VERCEL_DEPLOY.md` — step-by-step Vercel frontend + paid Render/VPS backend deployment guide.

## Quick start (local development)

1. Install backend dependencies:

   ```bash
   cd backend
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   ```

2. Start the backend:

   ```bash
   cd backend
   .venv/bin/python -m app
   ```

3. In a second terminal, start the frontend dev server:

   ```bash
   cd frontend
   npm install
   npm run dev
   ```

The frontend dev server proxies API, uploads, sitemap, robots, and health requests to the backend.

## Environment variables

Copy `.env.example` to `.env` and fill the required values. Key variables:

- `SECRET_KEY`
- `ENCRYPTION_KEY`
- `ADMIN_EMAILS`
- `ADMIN_PASSWORD`
- `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`, `GITHUB_REDIRECT_URI`
- `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`
- `PUBLIC_SITE_URL`, `PUBLIC_API_URL`, `CORS_ORIGINS`

If `SEED_DEFAULT_ADMINS=true`, default admin accounts are created from `DEFAULT_ADMIN_EMAILS` and `DEFAULT_ADMIN_PASSWORD`. The local `.env` contains working development credentials; change these before any real deployment.

## First run

1. Open the public site.
2. Follow the four-step introduction: Welcome → About Our Team → About Our Services → Portfolio.
3. Visit `/admin/login` to sign in as an admin.
4. The admin area lets you edit site identity, team content, services, packages, projects, project categories, media, technologies, testimonials, platforms, inquiries, revisions, activity, and backups.

## Project authoring guide

Create a project from `/admin/projects/new`. The editor has seven steps:

1. Basics: title, slug, category, status, publication state, short description, featured flag.
2. Story: overview, objectives, challenge, solution, outcome, development notes.
3. Features: title + description cards.
4. Media: cover media and gallery items.
5. Technologies: assign reusable technologies.
6. Links: label, URL, type, and approval flag.
7. Timeline & publish: working hours, hours type, calendar days, start and completion dates.

A project can be saved as a draft. Publishing a project validates required content. Draft and unpublished projects are never visible on the public site.

## Uploads and validation

The backend validates upload file type, size, and image/video dimensions. Images and videos are stored under the configured upload directory. Media in use cannot be deleted.

## Continue with Google

Sign-in pages include **Continue with Google** for both the public welcome gate and `/admin/login`.

1. Create an OAuth 2.0 Web application in Google Cloud Console.
2. Add the authorised redirect URI: `https://your-domain.example/api/v1/auth/google/callback`.
3. Set `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, and `GOOGLE_REDIRECT_URI` in `.env`.
4. Optional: restrict access with `GOOGLE_ALLOWED_EMAILS` / `GOOGLE_ALLOWED_DOMAINS`, or disable new account creation with `GOOGLE_SIGNUP_ENABLED=false`.

Flow:

- An existing account with the same verified Google email is linked and signed in.
- A new Google user gets an account and is asked to choose a password (at least 10 characters).
- After choosing that password, they can sign in with email + password after logout, or continue using Google.
- The three-dot header menu supports sign in, sign out and **Add new account** (signs out the current account and opens the add-account page).

## GitHub OAuth

GitHub OAuth is optional. Without credentials, manual platform profiles can still be created in the admin. To enable OAuth, set `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`, and `GITHUB_REDIRECT_URI` to match your GitHub OAuth app. The callback URL is:

`https://your-domain.example/api/v1/oauth/github/callback`

## Backups

Backups are ZIP archives containing a SQLite database snapshot and, optionally, uploaded media. Create them from `/admin/backups`. Each backup is verified for archive integrity and checksum. Download a backup from the same page.

Restore uses the CLI in `backend/scripts/restore_backup.py`. Stop the backend before restoring.

## Security notes

- Admin authentication uses scrypt password hashing, JWT access tokens, and rotating refresh tokens in an HttpOnly cookie.
- Admin APIs require a Bearer access token.
- Public content is filtered server-side; unpublished and archived content is not exposed.
- Contact submissions include a honeypot field.
- Rate limits are enabled.
- All content changes are recorded in revisions and the activity log.

## Known limitations

- No email delivery is implemented; contact form submissions are stored as inquiries only.
- GitHub OAuth (platform profiles) and Google OAuth (admin sign-in) are implemented.
- Backups are local files and are not encrypted.
- The portfolio intentionally contains only real project content; no sample or placeholder projects are invented.
