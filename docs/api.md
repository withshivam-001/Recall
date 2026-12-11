# API overview

FastAPI exposes OpenAPI at `/docs` and JSON endpoints under `/api/v1`.

- Auth: `GET /auth/me` accepts a Clerk session token as a Bearer token. Clerk handles sign-up, sign-in, profile updates, and sign-out in the frontend.
- Notes: list, create, read, edit, delete, publish, archive, restore, revisions, reviews.
- Search: full-text query and title suggestions.
- Collections: list, create, edit, delete.
- Workspace membership: list members, create invitations, list pending invitations, cancel a pending invitation. Member management requires an owner or admin; only owners can assign the admin role.

Workspace endpoints: `GET /workspaces/members`, `GET /workspaces/invitations`, `POST /workspaces/invitations`, and `DELETE /workspaces/invitations/{invitation_id}`. The invitation routes call Clerk's Backend API; accepting an invitation adds the authenticated user to the selected workspace on their next API request.

The API verifies Clerk tokens with Clerk's Python SDK and restricts requests to configured authorized frontend origins. On first authenticated use, it creates a local Recall user and workspace or links an existing user with the same verified email. Accepted workspace invitations are applied on the invitee's first authenticated request. Requests use Pydantic validation. Protected handlers enforce membership and workspace filters at the database query. Role checks protect member management, writes, and viewer draft access.
