# GroupProof

A checked contribution statement for university group assignments. See [PLAN.md](PLAN.md).

- `backend/`: FastAPI, SQLAlchemy, Alembic, PostgreSQL.
- `frontend/`: React, TypeScript, Tailwind CSS (Vite).

## Run with Docker

```sh
docker compose up --build
```

The app runs at http://localhost:5173 and the API at http://localhost:8000.

## Run locally

```sh
createdb groupproof
cd backend && cp .env.example .env && uv sync && uv run alembic upgrade head
uv run uvicorn app.main:app --reload
cd ../frontend && npm install && npm run dev
```
