# Architecture

```text
Browser (Next.js App Router, React, TypeScript)
  └── same-site HTTP-only auth cookies / JSON REST
      └── FastAPI /api/v1 (validation, auth, workspace and resource checks)
          ├── MongoDB Atlas (users, memberships, workspaces, notes, revisions, collections, notifications, activity)
          └── Redis (reserved for queue/cache integration; no job consumer enabled yet)
```

The frontend owns interaction state and presentation. FastAPI is the sole business API. MongoDB is the only application database. Atlas Search is enabled by configuration and has a local-development regex fallback. Review reminders and email delivery need a configured worker/provider before they can run in production.

## Project map

```text
frontend/app/          App Router public and authenticated pages
frontend/components/    Shared application shell
frontend/lib/           API client and shared types
backend/app/api.py      REST handlers and workspace guards
backend/app/core/       Settings and token/password security
backend/app/db/         Mongo connection and index setup
backend/app/schemas.py  Pydantic request and response validation
backend/scripts/        Development seed command
infrastructure/         Local MongoDB and Redis Compose services
docs/                   Architecture, data, search, and API guidance
design-system/          Canonical HTML component references
```

## Roadmap

1. Foundation: configuration, Mongo client/indexes, auth, shell.
2. Core: note CRUD, collections, drafts and publishing.
3. Search: Atlas Search index, autocomplete, filters and pagination.
4. Knowledge lifecycle: revisions, archive/restore, ownership, reviews and links.
5. Collaboration: invitations, role management, notifications and activity.
6. Production readiness: OAuth, verified email/password recovery, CSRF strategy, rate limiting, background worker, accessibility and deployment validation.
