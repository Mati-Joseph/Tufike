# Tufike · Kenya Trip Planner

Tufike helps travellers explore destinations across Kenya, inspect verified and unverified entry/conservation fees by visitor category, plan group trips with friends, and share community travel guides.  

## Stack
- **Frontend:** React + Vite (`client/`)
- **Backend:** Flask, SQLAlchemy, Alembic / Flask-Migrate, Marshmallow, Flask-JWT-Extended, Flask-Limiter (`server/`)
- **Database:** PostgreSQL (Neon in staging/production; local PostgreSQL or SQLite `:memory:` for tests)
- **Hosting:** Vercel (`client/`) · Render (`server/`) · Cloudflare DNS

## Repository Layout
- `client/` — React + Vite SPA (`src/App.jsx`, `src/components/`, `src/context/`, `src/services/api.js`)
- `server/` — Flask API (`app.py`, `models.py`, `schemas.py`, `routes_*.py`, `seed.py`, `migrations/`, `tests/`)
- `docs/` — Design system & wireframes (`docs/DESIGN.md`)
- `legacy/` — Archived v0 vanilla app (pre-migration reference, tagged `v0-legacy`)

## Local Setup

### Backend (`server/`)
1. Copy `server/.env.example` to `server/.env` and set `SECRET_KEY`, `DATABASE_URL` (double-quoted), and `CORS_ORIGINS`.
2. Install dependencies and run migrations/seeds:
   ```bash
   cd server
   pipenv install
   pipenv run flask db upgrade
   pipenv run python seed.py
   pipenv run flask run
   ```
3. Run tests:
   ```bash
   cd server && pipenv run pytest -q
   ```

### Frontend (`client/`)
1. Copy `client/.env.example` to `client/.env` (leave `VITE_API_URL` empty to use the Vite `/api` and `/health` proxy to `localhost:5000`, or set `http://localhost:5000`).
2. Install, lint, build, and run dev server:
   ```bash
   cd client
   npm install
   npm run lint && npm run build
   npm run dev
   ```

## Branch Flow
`feature/*` / `chore/*` (cut from `staging`) → `staging` → PR → `main`
