# Local setup guide

This guide covers the current Recall development stack: a Next.js frontend, a FastAPI backend, and MongoDB. Docker Compose also starts Redis, although the current app does not yet use it.

## Requirements

- Git, if you are cloning the project
- Python 3.12
- Node.js 22 and npm
- Docker Desktop with Docker Compose, or a local MongoDB 7 installation

You only need Docker if you want Compose to run MongoDB and Redis for you. The backend connects to MongoDB during startup and creates its indexes automatically.

## 1. Configure environment variables

From the repository root, create `.env` from the example if you do not already have one:

```powershell
Copy-Item .env.example .env
```

Set up a Clerk application as explained in [clerk-auth.md](clerk-auth.md). Put the key pair in the root `.env` for Compose and the backend, and in `frontend/.env.local` for the Next.js server. The secret key stays server-side; only the publishable key is exposed to the browser.

The checked-in `.env.example` has these local defaults:

```dotenv
MONGODB_URL=mongodb://localhost:27017
MONGODB_DATABASE=recall
REDIS_URL=redis://localhost:6379/0
CLERK_SECRET_KEY=sk_test_replace_with_your_key
CLERK_AUTHORIZED_PARTIES=http://localhost:3000
NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=pk_test_replace_with_your_key
FRONTEND_URL=http://localhost:3000
BACKEND_URL=http://localhost:8000
COOKIE_SECURE=false
ATLAS_SEARCH_ENABLED=false
```

Use `mongodb://localhost:27017` when the backend runs directly on your computer. If you run the whole stack in Docker Compose, the Compose file configures the API to connect to MongoDB and Redis by their service names (`mongodb` and `redis`).

If you use the Clerk CLI, it creates `frontend/.env.local`; otherwise copy `frontend/.env.local.example` to that path and set both Clerk keys. Keep `CLERK_SECRET_KEY` in the server-side env file only; do not put it in a `NEXT_PUBLIC_` variable. Google sign-in is configured as a social connection in Clerk Dashboard; Recall does not read `GOOGLE_CLIENT_ID` or `GOOGLE_CLIENT_SECRET`. `REDIS_URL` is configured but the app does not currently use Redis.

## 2. Start MongoDB

With Docker Desktop running, start only the local data services:

```powershell
docker compose -f infrastructure/docker-compose.yml up -d mongodb redis
```

Check their status:

```powershell
docker compose -f infrastructure/docker-compose.yml ps
```

MongoDB data and Redis data persist in named Docker volumes. To stop these services while keeping the data, run:

```powershell
docker compose -f infrastructure/docker-compose.yml down
```

## 3. Install and run the backend

In a new terminal, from the repository root:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

If PowerShell blocks virtual environment activation, use a terminal with permission to run the activation script, or invoke `.venv\Scripts\python.exe` directly from the `backend` directory. The API reads `.env` from the repository root.

The API is available at `http://localhost:8000`. Check `http://localhost:8000/health`; interactive API documentation is at `http://localhost:8000/docs`.

## 4. Install and run the frontend

Open another terminal at the repository root:

```powershell
cd frontend
Copy-Item .env.local.example .env.local
# Add both Clerk keys to .env.local before starting Next.js
npm ci
npm run dev
```

Before running this, create `frontend/.env.local` as described above. Open `http://localhost:3000`. The frontend calls `http://localhost:8000/api/v1` by default. If you change the API address, set `NEXT_PUBLIC_API_URL` in the frontend environment at build time, including the `/api/v1` suffix.

## 5. Create an account and use the app

Use `/sign-up` to create a Clerk user. The first authenticated API request creates that user's Recall account and workspace in MongoDB. Sign in at `/sign-in`; the avatar menu opens Clerk's profile and sign-out controls. Workspace owners and admins invite teammates from **Settings → Members**. Clerk emails the invitation link; Recall assigns the selected workspace role after the invitee accepts and signs in. Existing Clerk users can accept workspace invitations with the email address that received the invite.

## Run everything with Docker Compose

For a fully containerized local stack, set both Clerk keys in the repository root `.env`, then run:

```powershell
docker compose -f infrastructure/docker-compose.yml up --build -d
```

Open `http://localhost:3000`; the API and its docs are available at `http://localhost:8000` and `http://localhost:8000/docs`. View service logs with:

```powershell
docker compose -f infrastructure/docker-compose.yml logs -f api frontend
```

Stop the stack with `docker compose -f infrastructure/docker-compose.yml down`. Add `-v` only if you intend to delete the persisted MongoDB and Redis data volumes.

## Optional: MongoDB Atlas Search

Leave `ATLAS_SEARCH_ENABLED=false` for local MongoDB. To use Atlas Search, create the `recall_notes` search index described in [atlas-search.md](atlas-search.md), point `MONGODB_URL` to your Atlas connection string, and set `ATLAS_SEARCH_ENABLED=true`. Restart the API after changing the setting. With Atlas Search off, the API uses its local regex fallback.

## Common problems

- **API cannot connect to MongoDB:** confirm MongoDB is running and that `MONGODB_URL` matches where the API runs. A host-run API uses `localhost`; an API container uses the Compose service hostname `mongodb`.
- **Clerk says a key is missing or cannot verify `/app`:** set the same `CLERK_SECRET_KEY` in root `.env` (backend/Compose) and `frontend/.env.local` (Next.js server); set the matching publishable key in `frontend/.env.local` and root `.env` for the Compose build. Restart both services after changes. For a new development instance, run `npx -y clerk@latest init` from `frontend` to generate temporary keys.
- **API returns 401 for a signed-in user:** verify that the browser sends a Clerk session token and that `CLERK_AUTHORIZED_PARTIES` exactly matches the frontend origin.
- **`GET /api/v1/collections` returns 401:** this endpoint requires a signed-in user. Use `/sign-up` or `/sign-in` first.
- **Registration returns `500` with `NoneType ... users`:** restart Uvicorn after pulling the fix. The API now reads the Mongo database through its module after startup assigns the live connection.
- **Port 27017, 6379, 8000, or 3000 is busy:** stop the conflicting service or change the published port and matching connection URL.
- **Clerk profile cannot be loaded:** ensure the Clerk secret key is correct and the user has a verified primary email address.
- **Atlas Search returns an error:** confirm the Atlas index is named `recall_notes` and `ATLAS_SEARCH_ENABLED=true` only after creating it.
- **PowerShell cannot activate the venv:** use the `backend\.venv\Scripts\python.exe` executable to install requirements and start Uvicorn.

## Production configuration

Use Clerk production keys, a production MongoDB URI, HTTPS frontend origins in `CLERK_AUTHORIZED_PARTIES`, and HTTPS browser URLs. Create the Atlas Search index before enabling Atlas Search. Do not deploy with Clerk development keys or local HTTP origins.
