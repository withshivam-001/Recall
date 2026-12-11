# Recall

Recall is a search-first internal knowledge platform. The repo is a Next.js frontend and a Python FastAPI service backed by MongoDB. Redis is included in the local Compose stack but is not used by the current app yet.

## Architecture and roadmap

See [docs/architecture.md](docs/architecture.md), [docs/database.md](docs/database.md), [docs/atlas-search.md](docs/atlas-search.md), and [docs/api.md](docs/api.md). The implementation is organized around the requested sequence: foundation and auth; notes and collections; search; revisions and freshness; collaboration; production deployment.

## Run locally

See the [complete local setup guide](docs/setup.md) for prerequisites, Clerk configuration, Windows commands, Docker Compose, Atlas Search, and troubleshooting. Clerk user and account management details are in [docs/clerk-auth.md](docs/clerk-auth.md).

Quick start: configure Clerk keys in `.env` and `frontend/.env.local`, start MongoDB with `docker compose -f infrastructure/docker-compose.yml up -d mongodb`, then run the FastAPI backend from `backend` and the Next.js frontend from `frontend`. Open `http://localhost:3000`; API docs are at `http://localhost:8000/docs`.

Set `ATLAS_SEARCH_ENABLED=true` after creating the index described in `docs/atlas-search.md`. When disabled, the API uses a development-only MongoDB regex fallback. It is not intended as the production search implementation.

## Configuration

The frontend uses Clerk for sign-in, sign-up, and account management; FastAPI verifies Clerk sessions and retains Recall workspace membership in MongoDB. Keep the Clerk secret key and MongoDB URI server-side. See `.env.example`, the [setup guide](docs/setup.md), and the [Clerk guide](docs/clerk-auth.md). Enable Google as a social connection in Clerk Dashboard if needed.

## Design

The UI follows the Recall design system: white and cool-gray surfaces, Google Blue for actions, Inter typography, sentence-case labels, hairline borders, and restrained motion. Component reference HTML is in `design-system/components/`.
