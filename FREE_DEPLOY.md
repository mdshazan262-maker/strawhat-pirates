# Free Deployment — Railway (backend) + Vercel (frontend)

This is the **₹0/month** setup, with **no credit card required**:

| Part | Service | Free tier |
| --- | --- | --- |
| Backend (Flask + SQLite + uploads) | **Railway Free** | $5 usage credit/month, 0.5 GB persistent volume, 0.5 GB RAM / 1 vCPU per service |
| Frontend (React/Vite) | **Vercel Hobby** | Free static hosting + HTTPS + custom domain support on Hobby |

Do **not** use Render Starter for this — Render's persistent disk requires a paid instance (~$7/month). Render Free has no persistent disk, so the SQLite database and uploads would be erased on every restart.

> Railway Free notes:
> - New accounts start with a 30-day Trial. When the trial ends, open **Plans → Free plan** and redeploy the service. Do this promptly so the volume is retained.
> - Free services sleep after 5–10 minutes without outbound traffic and wake automatically on the next request (a few seconds).
> - Free volume size is **0.5 GB** total for the SQLite database + uploads + backups. Keep media compressed and clean up old uploads/backups; upgrade only if you outgrow it.

---

## 1. Deploy the backend on Railway

1. Go to [railway.com](https://railway.com) → **Login** with GitHub (`mdshazan262-maker`).
2. Click **New Project** → **Deploy from GitHub repo**.
3. If the private repo is not visible, click **Configure GitHub App** and grant access to `strawhat-pirates`.
4. Select `mdshazan262-maker/strawhat-pirates`.
   - Railway reads the `Dockerfile` at the repository root, which builds the Flask backend (the frontend folder is excluded via `.dockerignore`).
   - If Railway asks which service to deploy, choose the Docker service; it uses the root `Dockerfile`.
5. Wait for the first build/deploy to finish, then open the service and check these settings:
   - **Build → Builder:** Dockerfile (Railway usually auto-detects the root `Dockerfile`)
   - **Build → Root Directory:** leave blank
   - **Deploy → Healthcheck Path:** `/health`
   - **Deploy → Healthcheck Timeout:** `300`
   - **Networking → Generate Domain:** click it and copy the URL, e.g. `https://strawhat-backend-production.up.railway.app`
6. **Add the persistent volume**:
   - Service → **Settings → Volumes** (or **+ → Volume** on the project canvas) → **Add Volume**
   - **Mount Path:** `/data`
   - Keep the default size (0.5 GB on Free).
7. Open **Variables → Raw Editor** and paste:

```env
APP_ENV=production
DEBUG=false
SECRET_KEY=REPLACE_ME_1
ENCRYPTION_KEY=REPLACE_ME_2
COOKIE_SECURE=true
DATABASE_PATH=/data/strawhat.db
UPLOAD_DIR=/data/uploads
BACKUP_DIR=/data/backups
PUBLIC_SITE_URL=https://YOUR-APP.vercel.app
PUBLIC_API_URL=https://YOUR-APP.vercel.app
CORS_ORIGINS=https://YOUR-APP.vercel.app
FRONTEND_ADMIN_URL=https://YOUR-APP.vercel.app/admin
SEED_DEFAULT_ADMINS=true
ADMIN_EMAILS=your-email@gmail.com
ADMIN_PASSWORD=YourStrongPassword123!
WEB_CONCURRENCY=1
WEB_THREADS=8
```

Generate the two secrets locally (run twice, use different values):

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```

8. Save variables and let Railway redeploy (or click **Deploy**). Watch the logs for:
   - `Using detected Dockerfile!`
   - `Listening at: http://0.0.0.0:...`
9. Test the backend:

```bash
curl https://YOUR-SERVICE.up.railway.app/health
curl https://YOUR-SERVICE.up.railway.app/api/v1/public/site
```

Both should return JSON with status `200`. `/health` returns `{"status":"ok", ...}`.

10. On the first successful boot, Railway creates the admin account from `ADMIN_EMAILS` + `ADMIN_PASSWORD`. After you confirm login works, set `SEED_DEFAULT_ADMINS=false`.

---

## 2. Connect Vercel to Railway

Create `frontend/vercel.json` with your real Railway domain:

```json
{
  "$schema": "https://openapi.vercel.sh/vercel.json",
  "rewrites": [
    { "source": "/api/:path*", "destination": "https://YOUR-SERVICE.up.railway.app/api/:path*" },
    { "source": "/uploads/:path*", "destination": "https://YOUR-SERVICE.up.railway.app/uploads/:path*" },
    { "source": "/share/:path*", "destination": "https://YOUR-SERVICE.up.railway.app/share/:path*" },
    { "source": "/sitemap.xml", "destination": "https://YOUR-SERVICE.up.railway.app/sitemap.xml" },
    { "source": "/robots.txt", "destination": "https://YOUR-SERVICE.up.railway.app/robots.txt" },
    { "source": "/og-default.png", "destination": "https://YOUR-SERVICE.up.railway.app/og-default.png" },
    { "source": "/health", "destination": "https://YOUR-SERVICE.up.railway.app/health" },
    { "source": "/(.*)", "destination": "/index.html" }
  ]
}
```

Commit and push:

```bash
git add frontend/vercel.json
git commit -m "Point frontend rewrites to Railway backend"
git push
```

---

## 3. Deploy the frontend on Vercel (Free Hobby)

1. Go to [vercel.com/new](https://vercel.com/new) and sign in with GitHub.
2. Grant Vercel access to the private repo `mdshazan262-maker/strawhat-pirates` if needed.
3. Import the repo and configure:
   - **Root Directory:** `frontend`
   - **Framework Preset:** Vite
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
   - **Install Command:** default (or `npm install` if install fails)
   - **Environment Variables:** none required
4. Click **Deploy** (Hobby plan is free).
5. Copy your live URL, e.g. `https://strawhat-pirates.vercel.app`.

---

## 4. Update URLs and redeploy backend

In Railway → service → **Variables**, replace `YOUR-APP.vercel.app` in these values with your real Vercel domain:

```env
PUBLIC_SITE_URL=https://strawhat-pirates.vercel.app
PUBLIC_API_URL=https://strawhat-pirates.vercel.app
CORS_ORIGINS=https://strawhat-pirates.vercel.app
FRONTEND_ADMIN_URL=https://strawhat-pirates.vercel.app/admin
```

Railway redeploys automatically when variables change. Then open the Vercel URL and test.

---

## 5. Enable “Continue with Google” (optional, free)

1. Open [Google Cloud Console → Credentials](https://console.cloud.google.com/apis/credentials).
2. Configure the OAuth consent screen if prompted (External, add your own email as test user).
3. Create **Create Credentials → OAuth client ID → Web application**.
4. Add:
   - **Authorized JavaScript origins:** `https://YOUR-APP.vercel.app`
   - **Authorized redirect URIs:** `https://YOUR-APP.vercel.app/api/v1/auth/google/callback`
5. Add these variables in Railway and redeploy:

```env
GOOGLE_CLIENT_ID=...
GOOGLE_CLIENT_SECRET=...
GOOGLE_REDIRECT_URI=https://YOUR-APP.vercel.app/api/v1/auth/google/callback
GOOGLE_SIGNUP_ENABLED=true
```

Verify: `curl https://YOUR-APP.vercel.app/api/v1/auth/google/status` → `{"enabled":true}`.

---

## 6. Post-deploy checklist

- [ ] `https://YOUR-APP.vercel.app/` opens the public site
- [ ] First-visit Welcome gate shows login
- [ ] Admin login with `ADMIN_EMAILS` / `ADMIN_PASSWORD` works
- [ ] Refreshing `/admin` still loads (SPA rewrite working)
- [ ] Editing content in CMS reflects on public site
- [ ] Image upload works and is visible after a Railway redeploy/restart
- [ ] `SEED_DEFAULT_ADMINS` set to `false` after first login
- [ ] Railway plan switched to **Free** after the trial ends

---

## Free-tier limits to keep in mind

- **0.5 GB Railway volume** holds SQLite + uploads + backups together. Avoid large videos unless necessary; delete unused media/backups in the CMS.
- **Sleep/wake:** free backend sleeps when idle; first visit after a while may take a few seconds to wake.
- **$5 monthly Railway usage credit:** plenty for a low-traffic portfolio with sleeping services. If it runs out, the service pauses until next month — data stays on the volume.
- **Backups:** downloading/restoring backups uses the same 0.5 GB volume; keep only what you need.
- **Later:** if traffic grows, Railway Hobby ($5/mo) keeps the service always-on with a larger volume; Vercel can stay on Hobby.
