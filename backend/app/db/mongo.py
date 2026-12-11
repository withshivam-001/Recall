from pymongo import ASCENDING, DESCENDING, AsyncMongoClient
from app.core.config import settings

client: AsyncMongoClient | None = None
db = None


async def connect() -> None:
    global client, db
    client = AsyncMongoClient(settings.mongodb_url, serverSelectionTimeoutMS=5000)
    db = client[settings.mongodb_database]
    await client.admin.command("ping")
    await db.users.create_index("email", unique=True)
    await db.users.create_index("clerk_id", unique=True, sparse=True)
    await db.workspaces.create_index([("owner_id", ASCENDING)])
    await db.workspaces.create_index([("owner_id", ASCENDING), ("name", ASCENDING)], unique=True)
    await db.memberships.create_index([("workspace_id", ASCENDING), ("user_id", ASCENDING)], unique=True)
    await db.workspace_invitations.create_index(
        [("workspace_id", ASCENDING), ("email", ASCENDING)],
        unique=True,
        partialFilterExpression={"status": "pending"},
    )
    await db.workspace_invitations.create_index("invitation_id", unique=True)
    await db.notes.create_index([("workspace_id", ASCENDING), ("status", ASCENDING), ("updated_at", DESCENDING)])
    await db.notes.create_index([("workspace_id", ASCENDING), ("owner_id", ASCENDING)])
    await db.notes.create_index([("workspace_id", ASCENDING), ("collection_id", ASCENDING)])
    await db.notes.create_index([("workspace_id", ASCENDING), ("next_review_at", ASCENDING)])
    await db.collections.create_index([("workspace_id", ASCENDING), ("name", ASCENDING)], unique=True)
    await db.revisions.create_index([("workspace_id", ASCENDING), ("note_id", ASCENDING), ("created_at", DESCENDING)])
    await db.refresh_tokens.create_index("expires_at", expireAfterSeconds=0)
    await db.notifications.create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
    await db.activity.create_index([("workspace_id", ASCENDING), ("created_at", DESCENDING)])


async def close() -> None:
    if client:
        await client.close()
