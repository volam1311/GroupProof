# GroupProof

A checked contribution statement for university group assignments. A team connects the repository it already uses, adds the work GitHub cannot see, answers "who else should be on this?" when a pull request or issue closes, and each member checks their own section before the team exports a Markdown statement. See [PLAN.md](PLAN.md) for the product rules.

GroupProof never ranks people, prints counts beside names, reads diffs, or decides credit.

- `backend/`: FastAPI, SQLAlchemy 2, Alembic, PostgreSQL. Managed with `uv`.
- `frontend/`: React, TypeScript, Tailwind CSS, TanStack Query (Vite).
- `scripts/send_sample_webhook.py`: signs and sends sample GitHub webhooks to a running backend.

## Run with Docker

```sh
docker compose up --build
```

The app runs at http://localhost:5173 and the API at http://localhost:8000. Migrations run when the backend starts.

## Run locally

```sh
# Database (once)
createuser groupproof --pwprompt   # password: groupproof
createdb -O groupproof groupproof

# Backend
cd backend
cp .env.example .env               # set GROUPPROOF_SECRET_KEY
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload

# Frontend, in another terminal
cd frontend
npm install
npm run dev
```

Vite proxies `/api` to the backend, so the session cookie stays on one origin.

## Deploy to Render

`render.yaml` deploys one Docker web service from the root `Dockerfile`. The image builds the frontend and the backend serves it (`GROUPPROOF_FRONTEND_DIST`), so the app and API share one address. Data is kept in SQLite on a 1 GB persistent disk mounted at `/var/data`; migrations run each time the service starts.

1. In Render, choose New, then Blueprint, and select this repository.
2. Apply the blueprint. Render generates `GROUPPROOF_SECRET_KEY`; the public address comes from Render's `RENDER_EXTERNAL_URL`, so webhook URLs shown in the app are already correct.

Persistent disks need a paid instance (`plan: starter`). To run on the free plan instead, remove the `disk` block, set `plan: free`, and point `GROUPPROOF_DATABASE_URL` at `sqlite:////tmp/groupproof.db`; data is then wiped on every restart, redeploy, or sleep. Keep `GROUPPROOF_SECRET_KEY` unchanged once set, because stored GitHub tokens and webhook secrets are encrypted with a key derived from it.

To try the same image locally:

```sh
docker build -t groupproof .
docker run -p 8000:8000 -v groupproof-data:/var/data \
  -e GROUPPROOF_DATABASE_URL=sqlite:////var/data/groupproof.db \
  -e GROUPPROOF_SECRET_KEY=change-me -e GROUPPROOF_PUBLIC_BASE_URL=http://localhost:8000 \
  -e GROUPPROOF_FRONTEND_ORIGIN=http://localhost:8000 groupproof
```

## Deploy to Vercel

`vercel.json` deploys both halves as one project: the React build is served as static files and FastAPI runs as a Python function at `/api` (`api/index.py`), so the session cookie stays on one domain. Vercel installs the Python packages from `requirements.txt`, which is exported from `backend/uv.lock`; regenerate it after changing dependencies:

```sh
cd backend && uv export --no-dev --no-hashes --no-header --format requirements-txt -o ../requirements.txt
```

1. Create a hosted PostgreSQL database (for example Neon or Supabase) and run the migrations against it from your machine, using the direct (non-pooled) connection string:

   ```sh
   cd backend && GROUPPROOF_DATABASE_URL=<direct url> uv run alembic upgrade head
   ```

2. Import the repository in Vercel with the project root left as the repository root, and set these environment variables:

   | Variable | Value |
   |---|---|
   | `GROUPPROOF_DATABASE_URL` | The pooled connection string; `postgres://` URLs are accepted |
   | `GROUPPROOF_SECRET_KEY` | A long random string |
   | `GROUPPROOF_ENCRYPTION_KEY` | `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` |
   | `GROUPPROOF_SERVERLESS` | `true` |
   | `GROUPPROOF_COOKIE_SECURE` | `true` |
   | `GROUPPROOF_PUBLIC_BASE_URL` | `https://<your-app>.vercel.app` |
   | `GROUPPROOF_FRONTEND_ORIGIN` | `https://<your-app>.vercel.app` |

3. Deploy. Webhook payload URLs shown in the app will use the public base URL, so no tunnel is needed.

With `GROUPPROOF_SERVERLESS=true`, webhook deliveries are applied before GitHub gets its reply (functions stop once they respond) and database connections are not pooled between invocations. Keep the encryption key fixed once set: changing it makes stored tokens and webhook secrets unreadable. The rate limiter keeps its counts in memory, so on Vercel it only limits requests that reach the same function instance.

## Connect a GitHub repository

1. In the app, open Team and repository. The project owner enters `owner/name`, reads what is collected, and confirms the team agreed.
2. Optionally paste a fine-grained personal access token limited to that repository with read-only Contents, Pull requests, Issues, and Metadata. The token is encrypted at rest. It is needed to backfill existing history and to read `Co-authored-by` trailers on commits.
3. On GitHub, open the repository's Settings, then Webhooks, then Add webhook. Use the payload URL and secret shown in the app, content type `application/json`, and the events Pull requests, Pull request reviews, and Issues.

GitHub has to reach the payload URL. For local development, run a tunnel to port 8000 (for example `cloudflared tunnel --url http://localhost:8000`) and set `GROUPPROOF_PUBLIC_BASE_URL` to the tunnel URL before connecting.

Webhook deliveries are verified with HMAC SHA-256, de-duplicated by delivery id, and applied one at a time per repository in the order received. A copy older than what is stored never overwrites it. Failed deliveries are kept and can be retried from the app. Backfill can be repeated safely.

## Try it without GitHub

With the backend running and a repository connected in the app, replay the PLAN.md section 11 example:

```sh
cd backend
uv run python ../scripts/send_sample_webhook.py \
  --url http://127.0.0.1:8000/api/webhooks/github/1 \
  --secret <secret shown in the app> \
  --repo campusbite/web \
  --alex <alex's github login> --minh <...> --sarah <...> --james <...>
```

Members set their GitHub login under Team and repository so events are matched to them.

## Tests

```sh
cd backend && uv run pytest
```

`tests/test_first_slice.py` runs the nine steps of PLAN.md section 13 through the API and checks the exported Markdown: name order, both authorship sentences, both people on the corrected event, the manual test plan, the original URLs, and no counts or percentages.

## Configuration

| Variable | Purpose |
|---|---|
| `GROUPPROOF_DATABASE_URL` | SQLAlchemy URL, default local PostgreSQL |
| `GROUPPROOF_SECRET_KEY` | Signs session cookies; also derives the encryption key if none is set |
| `GROUPPROOF_ENCRYPTION_KEY` | Optional Fernet key for tokens and webhook secrets |
| `GROUPPROOF_PUBLIC_BASE_URL` | Base URL GitHub uses for webhooks |
| `GROUPPROOF_FRONTEND_ORIGIN` | Used for CORS and invite links |
| `GROUPPROOF_COOKIE_SECURE` | Set to `true` behind HTTPS |
