# RelayVault ₹0 Cloud Deployment Guide (Aiven Postgres + Render + Vercel)

Deploy RelayVault so other users can sign in with their own isolated accounts — with **no credit card** required on Render, Aiven, or Vercel free tiers.

> **Important honesty note:** Free tiers have strict limits (Render sleeps after 15 min inactivity with ~30–60s cold starts; Aiven Free Postgres caps at 1 GB disk and 20 connections and powers off when idle). No third-party cloud is guaranteed free or unlimited forever.

## Architecture

```
User Browser ──► Vercel (React Frontend, ₹0)
                     │ HTTPS + Bearer JWT
                     ▼
                 Render Free Web Service (FastAPI + Docker, ₹0)
                     │ SSL (sslmode=require)
                     ▼
                 Aiven Free PostgreSQL (1 GB + Fernet-encrypted secrets, ₹0)
```

## Security Guarantees in Cloud Mode

- Every user signs up with email + password (`scrypt` hashed, random salt) and receives an HS256 JWT.
- Every workspace, connection, tool, approval, log, usage summary, and backup export is scoped strictly to `owner_user_id`.
- Credentials stored in `encrypted_secrets` are encrypted with `Fernet` (`RELAYVAULT_MASTER_KEY`). Never stored plaintext.
- Local `stdio` MCP commands and remote shutdown endpoints are **hard-blocked** in cloud mode.
- The server refuses to start in cloud mode if `RELAYVAULT_MASTER_KEY` or `RELAYVAULT_JWT_SECRET` is missing.

## Step 1 — Create Free Aiven PostgreSQL Database

1. Sign up at [aiven.io](https://aiven.io) (no credit card needed for Free plan).
2. Create **PostgreSQL → Free Plan**.
3. Copy the **Service URI** (looks like `postgres://avnadmin:...@host:port/defaultdb?sslmode=require`).
4. Keep this URI secret — never paste it into Git or chat.

## Step 2 — Generate Your Encryption Key (run locally once)

```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Save that output safely — losing `RELAYVAULT_MASTER_KEY` makes stored encrypted secrets unreadable.

## Step 3 — Deploy Backend to Render (Free Docker Web Service)

1. Push your repo to **GitHub** (double-check `.gitignore` excludes `.env`, `data/`, `*.db`, and any real secrets!).
2. Go to [render.com](https://render.com) → **New → Blueprint** and select your repo (reads `render.yaml`).
3. Set these secret environment variables in Render Dashboard:
   - `RELAYVAULT_DB_URL` = your Aiven PostgreSQL URI (`?sslmode=require`)
   - `RELAYVAULT_MASTER_KEY` = key generated in Step 2
   - `RELAYVAULT_FRONTEND_ORIGIN` = your Vercel URL (fill in after Step 4, e.g. `https://relayvault.vercel.app`)
   - `RELAYVAULT_ALLOWED_HOSTS` = `["your-service.onrender.com"]`
4. Deploy. Render builds `backend/Dockerfile`, runs `alembic upgrade head`, and starts FastAPI on `/api/health`.

## Step 4 — Deploy Frontend to Vercel (Free Hobby)

1. Go to [vercel.com](https://vercel.com) → **Add New Project** → import your GitHub repo.
2. Set **Root Directory** to `frontend`.
3. Add environment variable:
   - `VITE_API_URL` = `https://your-service.onrender.com` (no trailing slash)
4. Deploy (Vercel reads `frontend/vercel.json` for SPA routes + security headers).
5. Copy the resulting `https://...vercel.app` URL back into Render's `RELAYVAULT_FRONTEND_ORIGIN` and redeploy Render once.

## Step 5 — Smoke Check

1. Open your Vercel URL → you will see the **Sign in / Create account** screen (only shown in cloud mode; local mode still opens straight to the dashboard).
2. Register User A → create a connection (note: only **remote HTTPS Streamable HTTP** MCP servers or mock adapters work in cloud mode).
3. Register User B in an incognito tab → confirm User B **cannot** see User A's workspaces, connections, logs, or approvals.
