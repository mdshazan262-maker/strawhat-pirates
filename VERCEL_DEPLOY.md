# Deploying Strawhat Pirates with Vercel

This project has a React/Vite frontend and a Flask backend that stores data in SQLite and keeps uploaded media on disk.

**Recommended setup:**

- **Frontend** (static Vite build) → **Vercel**
- **Backend** (Flask API + SQLite + uploads) → **Render / Railway / a VPS** with a persistent disk

> Want everything **free with no credit card**? Use **[`FREE_DEPLOY.md`](FREE_DEPLOY.md)**: Railway Free for the backend (0.5 GB persistent volume, $5 monthly usage credit) + Vercel Hobby for the frontend. Render's persistent disk requires a paid instance.
>
> Want **everything on Render** instead? See **[`RENDER_DEPLOY.md`](RENDER_DEPLOY.md)** (Render Web Service backend + Render Static Site frontend; free demo or Starter $7/mo + disk for persistent data).

Vercel Functions are serverless: their filesystem is read-only except `/tmp` and is wiped between cold starts/instances. A full backend on Vercel would lose the SQLite database, admin accounts, uploaded media and backups, and OAuth state would not be reliable across instances. Putting only the frontend on Vercel and keeping the backend on a persistent-disk host avoids all of that.

---

## 1. Deploy the backend (Render example)

The repo already contains a production `backend/Dockerfile` (Gunicorn + volume permission handling) and `backend/.dockerignore`.

1. Go to [Render](https://dashboard.render.com) → **New +** → **Web Service**.
2. Connect the GitHub repo `mdshazan262-maker/strawhat-pirates`.
3. Configure:
   - **Root Directory:** `backend` — or leave it blank. The repo has both `backend/Dockerfile` and a root `Dockerfile` (for Render's default settings), so either works.
   - **Runtime:** Docker (auto-detected)
   - **Instance Type:** Starter (persistent disks require a paid instance; free instances cannot attach a disk)
   - **Health Check Path:** `/health`
4. Add a **Persistent Disk**:
   - **Mount Path:** `/data`
   - **Size:** 1 GB (or more)
5. Add these environment variables (replace placeholder values):

```env
APP_ENV=production
DEBUG=false
SECRET_KEY=<random 48+ char secret>
ENCRYPTION_KEY=<different random 48+ char secret>
COOKIE_SECURE=true

DATABASE_PATH=/data/strawhat.db
UPLOAD_DIR=/data/uploads
BACKUP_DIR=/data/backups

PUBLIC_SITE_URL=https://YOUR-APP.vercel.app
PUBLIC_API_URL=https://YOUR-APP.vercel.app
CORS_ORIGINS=https://YOUR-APP.vercel.app
FRONTEND_ADMIN_URL=https://YOUR-APP.vercel.app/admin

# Creates the first admin on the very first boot. Set to false after it works.
SEED_DEFAULT_ADMINS=true
ADMIN_EMAILS=you@example.com
ADMIN_PASSWORD=<strong-password-at-least-10-chars>

# Optional: Google sign-in
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
GOOGLE_REDIRECT_URI=https://YOUR-APP.vercel.app/api/v1/auth/google/callback
GOOGLE_SIGNUP_ENABLED=true
```

Generate secrets locally:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```

6. Click **Create Web Service** and wait for the deploy.
7. Test the backend:

```bash
curl https://YOUR-SERVICE.onrender.com/health
curl https://YOUR-SERVICE.onrender.com/api/v1/public/site
```

Both should return JSON with `200`.

> Using a VPS instead? Copy `.env.example` to `.env`, fill the same values, set `PUBLIC_SITE_URL`/`PUBLIC_API_URL`/`CORS_ORIGINS` to the Vercel URL, then run `docker compose up -d --build`. Put HTTPS in front of port `8000` (Caddy, Nginx + Let's Encrypt, or Cloudflare Tunnel) so Vercel can proxy to it over HTTPS.

---

## 2. Connect Vercel to the backend

Create `frontend/vercel.json` (replace `YOUR-SERVICE.onrender.com` with your real backend host):

```json
{
  "$schema": "https://openapi.vercel.sh/vercel.json",
  "rewrites": [
    { "source": "/api/:path*", "destination": "https://YOUR-SERVICE.onrender.com/api/:path*" },
    { "source": "/uploads/:path*", "destination": "https://YOUR-SERVICE.onrender.com/uploads/:path*" },
    { "source": "/share/:path*", "destination": "https://YOUR-SERVICE.onrender.com/share/:path*" },
    { "source": "/sitemap.xml", "destination": "https://YOUR-SERVICE.onrender.com/sitemap.xml" },
    { "source": "/robots.txt", "destination": "https://YOUR-SERVICE.onrender.com/robots.txt" },
    { "source": "/og-default.png", "destination": "https://YOUR-SERVICE.onrender.com/og-default.png" },
    { "source": "/health", "destination": "https://YOUR-SERVICE.onrender.com/health" },
    { "source": "/(.*)", "destination": "/index.html" }
  ]
}
```

Commit and push it:

```bash
git add frontend/vercel.json
git commit -m "Add Vercel rewrites for backend API"
git push
```

The frontend calls relative URLs (`/api/...`, `/uploads/...`), so no frontend env vars or code changes are needed. Vercel proxies those paths to the backend, which also keeps auth cookies first-party on the Vercel domain.

---

## 3. Deploy the frontend on Vercel

1. Go to [vercel.com/new](https://vercel.com/new) and sign in with GitHub.
2. If the private repo is not listed, click **Adjust GitHub App Permissions** and grant access to `strawhat-pirates`.
3. Click **Import** next to `mdshazan262-maker/strawhat-pirates`.
4. Configure the project:
   - **Project Name:** `strawhat-pirates` (or anything you like)
   - **Root Directory:** click **Edit** → select `frontend`
   - **Framework Preset:** Vite
   - **Build Command:** `npm run build` (default)
   - **Output Directory:** `dist` (default)
   - **Install Command:** leave default (or set `npm install` if the lockfile causes trouble)
   - **Environment Variables:** none required
5. Click **Deploy**.
6. Open the generated URL, for example `https://strawhat-pirates.vercel.app`.

---

## 4. Update URLs after the first Vercel deploy

Go back to the backend host (Render → Environment) and replace the placeholder Vercel domain with your real one in:

- `PUBLIC_SITE_URL`
- `PUBLIC_API_URL`
- `CORS_ORIGINS`
- `FRONTEND_ADMIN_URL`
- `GOOGLE_REDIRECT_URI` (if using Google sign-in)

Save the changes so the backend restarts with the new values.

If you add a custom domain later (Vercel → Project → Settings → Domains), update these env vars again and redeploy the backend.

---

## 5. Enable “Continue with Google” (optional)

1. Open [Google Cloud Console → Credentials](https://console.cloud.google.com/apis/credentials).
2. Create an **OAuth 2.0 Client ID** of type **Web application**.
3. Add **Authorized JavaScript origins**:
   ```
   https://YOUR-APP.vercel.app
   ```
4. Add **Authorized redirect URIs** (must match exactly):
   ```
   https://YOUR-APP.vercel.app/api/v1/auth/google/callback
   ```
5. Copy the Client ID and Client Secret into the backend environment variables:
   ```env
   GOOGLE_CLIENT_ID=...
   GOOGLE_CLIENT_SECRET=...
   GOOGLE_REDIRECT_URI=https://YOUR-APP.vercel.app/api/v1/auth/google/callback
   ```
6. Restart/redeploy the backend and verify:

```bash
curl https://YOUR-APP.vercel.app/api/v1/auth/google/status
# {"enabled":true}
```

---

## 6. Post-deploy checks

- [ ] `https://YOUR-APP.vercel.app/` loads the public site.
- [ ] First-visit Welcome screen shows the login gate.
- [ ] Admin login works and `/admin` loads after refresh.
- [ ] Three-dot menu → Admin dashboard / My account / Add new account work.
- [ ] Editing content in the CMS updates the public site after refresh.
- [ ] Image upload works and `/uploads/...` loads through the Vercel domain.
- [ ] “Continue with Google” signs in and asks a new user to set a password.
- [ ] After a backend redeploy/restart, content and admin accounts are still there (confirms the persistent disk is working).
- [ ] After the first admin login, set `SEED_DEFAULT_ADMINS=false` on the backend.

---

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| Refreshing `/admin` or a portfolio URL gives 404 | Make sure `frontend/vercel.json` contains the `"/(.*)"` → `/index.html` rewrite, and that Vercel's Root Directory is `frontend`. |
| `/api/...` returns 404 or “Unable to reach the server” | Check the backend hostname in `frontend/vercel.json`; test `https://YOUR-SERVICE.onrender.com/health`. Free backend instances may take time to wake up. |
| Login works, but data disappears after a restart | The disk is not mounted or the env paths are wrong. Use `/data/strawhat.db`, `/data/uploads`, `/data/backups` and mount the disk at `/data`. |
| `403 Request origin is not allowed` | `CORS_ORIGINS` must exactly match the site origin, e.g. `https://YOUR-APP.vercel.app`, with no trailing slash. |
| Google login returns `redirect_uri_mismatch` or `invalid_state` | The Google Console redirect URI and `GOOGLE_REDIRECT_URI` must both be `https://YOUR-APP.vercel.app/api/v1/auth/google/callback`. Use one backend instance and confirm the URL has no trailing slash. |
| Build fails on dependency install | Set Vercel's Install Command to `npm install` and redeploy. |
| Large video upload fails | Vercel proxies uploads to the backend; for very large media move storage to S3/R2/Vercel Blob or upload directly to the backend origin. |

---

## Why not put the whole Flask app on Vercel?

Vercel serverless functions can run Flask, but:

- SQLite writes can only go to `/tmp` and are **not persistent** — every deploy/cold start/instance gets its own database.
- Uploaded media and backups disappear.
- OAuth state/tickets can be lost between function instances.
- Request bodies are limited (4.5 MB on Vercel Functions), below the app's 80 MB video limit.

For a production-ready CMS with real data, use the split setup above. Moving 100% to Vercel would require replacing SQLite with a hosted database (Turso/Neon/Supabase) and file storage with Vercel Blob/S3.
