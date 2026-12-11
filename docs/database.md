# MongoDB data design

All resource documents are scoped by `workspace_id`; authenticated handlers derive that ID from a signed token and confirm active membership. The browser never selects its own workspace scope.

| Collection | Purpose | Important fields |
|---|---|---|
| users | Identity and Argon2 hash | email, name, password_hash |
| workspaces | Tenant root | name, owner_id |
| memberships | User role in tenant | workspace_id, user_id, role |
| workspace_invitations | Pending or completed team invites | workspace_id, email, role, invitation_id, status |
| notes | Knowledge documents | title, content (Tiptap JSON), plain_text_content, status, owner_id, collection_id, review dates |
| collections | Note grouping | workspace_id, name, description, owner_id |
| revisions | Immutable pre-edit snapshots | workspace_id, note_id, editor_id, snapshot, created_at |
| refresh_tokens | Rotating/revocable sessions | token_hash, user_id, workspace_id, expires_at |
| notifications | Per-user inbox | workspace_id, user_id, kind, read_at |
| activity | Audit timeline | workspace_id, actor_id, action, resource_id |

The API creates unique email and membership indexes, allows one pending invitation per workspace email, and indexes common workspace/status, owner, collection, review-date, revision-history and notification queries at startup. Use replica-set Atlas deployments if transaction-backed multi-document operations are added. No relational database is used.
