# Deploying Everything on Render (Only Render)

You can run the whole app on Render with two services:

1. **Backend Web Service** — Flask API, SQLite, uploads, backups
2. **Frontend Static Site** — React/Vite build, proxy `/api/*` to the backend

## Render free vs paid — read this first

| Setup | Monthly cost | Data survives restart / sleep / redeploy? |
| --- | --- | --- |
| Backend **Free** + Static Site Free | $0 | **No** — SQLite DB, CMS edits, uploads, backups are wiped every time the service spins down (15 min idle), restarts, or redeploys |
| Backend **Starter ($7)** + Disk 1 GB ($0.25) + Static Site Free | ~$7.25 (~₹630) | **Yes** — always on, SQLite + uploads persist |
| Railway Free backend + Render/Vercel static frontend | $0 | **Yes** — 0.5 GB volume, sleeps 5–10 min on idle |

**Bottom line:** Render Free is fine for a preview/demo, but a working CMS with saved content needs a persistent disk. Render only offers disks on paid instances. For a true free persistent option use Railway Free for the backend (see `FREE_DEPLOY.md`).

---

## Part 1 — Backend Web Service

1. Go to [dashboard.render.com](https://dashboard.render.com) → **New +** → **Web Service**.
2. Connect the GitHub repo `mdshazan262-maker/strawhat-pirates` (grant Render access if needed).
3. Configure:
   - **Name:** `strawhat-backend`
   - **Region:** Singapore (closest to India)
   - **Branch:** `main`
   - **Root Directory:** leave blank (root `Dockerfile` is included) or set `backend`
   - **Runtime:** Docker
   - **Instance Type:** **Free** (demo only) or **Starter $7/mo** (persistent, recommended for real use)
   - **Health Check Path:** `/health`
4. **Persistent Disk** (Starter/paid plans only):
   - **Name:** `strawhat-data`
   - **Mount Path:** `/data`
   - **Size:** 1 GB ($0.25/month)
5. Add environment variables:

```env
APP_ENV=production
DEBUG=false
SECRET_KEY=<random-40-plus-chars>
ENCRYPTION_KEY=<different-random-40-plus-chars>
COOKIE_SECURE=true
DATABASE_PATH=/data/strawhat.db
UPLOAD_DIR=/data/uploads
BACKUP_DIR=/data/backups
PUBLIC_SITE_URL=https://strawhat-pirates.onrender.com
PUBLIC_API_URL=https://strawhat-pirates.onrender.com
CORS_ORIGINS=https://strawhat-pirates.onrender.com
FRONTEND_ADMIN_URL=https://strawhat-pirates.onrender.com/admin
SEED_DEFAULT_ADMINS=true
ADMIN_EMAILS=your-email@gmail.com
ADMIN_PASSWORD=YourStrongPassword123!
WEB_CONCURRENCY=1
WEB_THREADS=8
```

Generate secrets:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```

6. Click **Create Web Service**. Wait for the build (uses the root `Dockerfile`).
7. Copy the actual service URL (for example `https://strawhat-backend.onrender.com`) and verify:

```bash
curl https://YOUR-BACKEND.onrender.com/health
```

Expected: `{"status":"ok", ...}`.

> On the Free instance, every spin-down wipes the filesystem. The app re-seeds default content and the admin account on the next boot, but any CMS edits or uploads made after that are lost. On Starter + Disk, data stays in `/data` across restarts and deploys.

---

## Part 2 — Frontend Static Site

1. Render Dashboard → **New +** → **Static Site**.
2. Connect the same repo `mdshazan262-maker/strawhat-pirates`.
3. Configure:
   - **Name:** `strawhat-pirates`
   - **Branch:** `main`
   - **Root Directory:** `frontend`
   - **Build Command:** `npm install && npm run build`
   - **Publish Directory:** `dist`
4. Click **Create Static Site** and wait for the build.
5. Open the static site → **Redirects/Rewrites** tab → add these rules **in this order** (Replace `YOUR-BACKEND.onrender.com` with your real backend host):

| Source | Destination | Action |
| --- | --- | --- |
| `/api/*` | `https://YOUR-BACKEND.onrender.com/api/*` | Rewrite |
| `/uploads/*` | `https://YOUR-BACKEND.onrender.com/uploads/*` | Rewrite |
| `/share/*` | `https://YOUR-BACKEND.onrender.com/share/*` | Rewrite |
| `/sitemap.xml` | `https://YOUR-BACKEND.onrender.com/sitemap.xml` | Rewrite |
| `/robots.txt` | `https://YOUR-BACKEND.onrender.com/robots.txt` | Rewrite |
| `/og-default.png` | `https://YOUR-BACKEND.onrender.com/og-default.png` | Rewrite |
| `/health` | `https://YOUR-BACKEND.onrender.com/health` | Rewrite |
| `/*` | `/index.html` | Rewrite |

The catch-all `/* → /index.html` must be last so React Router pages like `/admin` and `/portfolio/...` work on refresh.
The specific rewrites keep API/auth cookies first-party on the static site domain, so no CORS or frontend env vars are needed.

6. Copy your static site URL (e.g. `https://strawhat-pirates.onrender.com`).

---

## Part 3 — Connect the frontend URL in backend variables

In Render → `strawhat-backend` → **Environment** update these to your real static site URL:

```env
PUBLIC_SITE_URL=https://strawhat-pirates.onrender.com
PUBLIC_API_URL=https://strawhat-pirates.onrender.com
CORS_ORIGINS=https://strawhat-pirates.onrender.com
FRONTEND_ADMIN_URL=https://strawhat-pirates.onrender.com/admin
```

Save → backend redeploys automatically. Then open the static site URL and test.

---

## Part 4 — Google sign-in (optional)

1. [Google Cloud Console → Credentials](https://console.cloud.google.com/apis/credentials) → Create OAuth client ID → **Web application**.
2. Add:
   - **Authorized JavaScript origins:** `https://strawhat-pirates.onrender.com`
   - **Authorized redirect URIs:** `https://strawhat-pirates.onrender.com/api/v1/auth/google/callback`
3. Add backend variables and redeploy:

```env
GOOGLE_CLIENT_ID=...
GOOGLE_CLIENT_SECRET=...
GOOGLE_REDIRECT_URI=https://strawhat-pirates.onrender.com/api/v1/auth/google/callback
GOOGLE_SIGNUP_ENABLED=true
```

Verify: `curl https://strawhat-pirates.onrender.com/api/v1/auth/google/status` → `{"enabled":true}`.

---

## Post-deploy test checklist

- [ ] Static site URL shows the public website
- [ ] First-visit Welcome login gate works
- [ ] Admin login works with `ADMIN_EMAILS` / `ADMIN_PASSWORD`
- [ ] Refreshing `/admin` does not 404
- [ ] CMS edit appears on the public site
- [ ] Image upload works and survives a redeploy (on Starter + Disk)
- [ ] On Free instance, understand that data resets after idle spin-down
- [ ] After first login, set `SEED_DEFAULT_ADMINS=false`

## Notes

- Render Free services spin down after 15 minutes idle and take about a minute to wake.
- Render Static Site rewrite proxy handles API methods, cookies, and query strings, but very large uploads may be limited by proxy body/time limits; keep media files moderate.
- Add a custom domain in Render later if you want; then update the backend URL variables and Google redirect URI to the custom domain.
