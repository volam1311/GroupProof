# GroupProof

GroupProof helps a university group put together a contribution statement that everyone has checked before it is handed in.

The team connects the GitHub repository it already uses and adds the work GitHub cannot see, such as documents, designs, and meetings. When a pull request is merged or an issue is closed, the team answers one question: who else should be on this? Each member then writes and checks their own section, and the team exports the statement as Markdown with links back to every source.

GroupProof never ranks people, prints counts or percentages beside names, reads code diffs, or decides who deserves credit. A recorded event shows that something happened, not who did the work or how well. The product rules are in [PLAN.md](PLAN.md).

## How it works

```mermaid
flowchart TD
    subgraph setup["Step 1: set up"]
        A["Owner creates a project<br/>course, deadline, task labels"] --> B["Teammates join with an invite link"]
        B --> C["Each member enters their GitHub username"]
        A --> D["Owner connects the repository<br/>after the team agrees to what is collected"]
    end

    subgraph collect["Step 2: collect evidence"]
        E["GitHub webhooks<br/>pull requests, reviews, issues"] --> G["Evidence log"]
        F["Optional backfill with a read-only token<br/>existing history and Co-authored-by names"] --> G
        H["Manual evidence<br/>documents, designs, meetings"] --> G
    end

    subgraph settle["Step 3: settle"]
        I["Still to settle list"]
        I --> J["Who else should be on this?<br/>answer or skip"]
        I --> K["Confirm or reject suggested task labels"]
        I --> L["Dispute a record<br/>history is kept"]
    end

    subgraph statement["Step 4: statement"]
        M["Each member writes their own section"] --> N["Each member checks their section<br/>editing clears the check"]
        N --> O["Export Markdown<br/>sections in name order, original links"]
        O --> P["Snapshot saved<br/>records who had checked"]
    end

    C --> G
    D --> E
    D --> F
    G --> I
    J --> M
    K --> M
    L --> M
```

Every record names the GitHub account that GitHub recorded and, separately, the people the team also names. Shared work is listed under each person named on it, so no one's line is empty because someone else's account pressed merge.

### What happens when GitHub sends an event

```mermaid
flowchart LR
    A["GitHub sends a webhook"] --> B{"Signature valid?<br/>HMAC SHA-256"}
    B -- No --> X["Rejected, 401"]
    B -- Yes --> C{"Delivery id seen before?"}
    C -- Yes --> Y["Ignored as a duplicate"]
    C -- No --> D["Stored as received<br/>GitHub gets its reply"]
    D --> E["Applied in the background,<br/>one at a time per repository,<br/>in the order received"]
    E --> F{"Older than the stored copy?"}
    F -- Yes --> Z["Skipped, so a record never moves backwards"]
    F -- No --> G["Evidence record created or updated<br/>reviewers and co-authors named"]
    G --> H["If merged or closed,<br/>the who else question opens"]
    E -. error .-> R["Marked failed,<br/>can be retried from the app"]
```

## Project layout

| Path | What it is |
|---|---|
| `backend/` | FastAPI, SQLAlchemy 2, and Alembic, managed with `uv`. PostgreSQL or SQLite. |
| `frontend/` | React, TypeScript, Tailwind CSS, and TanStack Query, built with Vite. |
| `scripts/send_sample_webhook.py` | Signs and sends sample GitHub webhooks to a running backend. |
| `Dockerfile` | One image in which the backend also serves the built frontend. |
| `docker-compose.yml` | PostgreSQL, backend, and frontend for local development. |

## Run it

### With Docker Compose

```sh
docker compose up --build
```

The app opens at http://localhost:5173 and the API at http://localhost:8000. Migrations run when the backend starts.

### Without Docker

```sh
# Database, once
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

Vite forwards `/api` to the backend, so the app and API share one address and the sign-in cookie works.

## Connect a GitHub repository

1. In the app, open Team and repository. The project owner enters the repository as `owner/name` (for example `campusbite/web`) or pastes its GitHub link, reads what is collected, and confirms the team agreed.
2. Optionally, paste a fine-grained personal access token limited to that repository, with read-only Contents, Pull requests, Issues, and Metadata. It is stored encrypted. Without it, GroupProof only sees events from the moment the webhook is added and cannot read `Co-authored-by` names on commits.
3. On GitHub, open the repository's Settings, then Webhooks, then Add webhook. Paste the payload URL and secret shown in the app, set the content type to `application/json`, and choose the events Pull requests, Pull request reviews, and Issues.
4. Each member enters their GitHub username under Team and repository, so events are matched to them.

GitHub has to be able to reach the payload URL. For local development, run a tunnel to port 8000 (for example `cloudflared tunnel --url http://localhost:8000`) and set `GROUPPROOF_PUBLIC_BASE_URL` to the tunnel address before connecting.

## Try it without GitHub

With the backend running and a repository connected, replay the example from PLAN.md section 11:

```sh
cd backend
uv run python ../scripts/send_sample_webhook.py \
  --url http://127.0.0.1:8000/api/webhooks/github/1 \
  --secret <secret shown in the app> \
  --repo campusbite/web \
  --alex <alex's github username> --minh <...> --sarah <...> --james <...>
```

## Tests

```sh
cd backend && uv run pytest
```

`tests/test_first_slice.py` runs the nine steps of PLAN.md section 13 through the API and checks the exported Markdown: sections in name order, both authorship sentences, both people on the corrected event, the manually added test plan, the original links, and no counts or percentages.

## Configuration

All settings are environment variables, and the backend also reads `backend/.env`.

| Variable | Purpose |
|---|---|
| `GROUPPROOF_DATABASE_URL` | Database URL. Defaults to local PostgreSQL; `sqlite:///path` also works. |
| `GROUPPROOF_SECRET_KEY` | Signs sign-in cookies, and derives the encryption key when none is set. Keep it unchanged once in use. |
| `GROUPPROOF_ENCRYPTION_KEY` | Optional Fernet key for stored tokens and webhook secrets. |
| `GROUPPROOF_PUBLIC_BASE_URL` | Address GitHub uses to reach the webhook endpoint. |
| `GROUPPROOF_FRONTEND_ORIGIN` | Address of the app, used for invite links and CORS. |
| `GROUPPROOF_COOKIE_SECURE` | Set to `true` when served over HTTPS. |
| `GROUPPROOF_FRONTEND_DIST` | Folder of a built frontend for the backend to serve. Empty when Vite serves it. |
