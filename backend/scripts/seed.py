import asyncio
from datetime import datetime, timedelta, timezone
from app.db.mongo import connect, close
from app.db import mongo
from app.core.security import hash_password


async def main():
    await connect()
    email = "demo@recall.local"
    user = await mongo.db.users.find_one({"email": email})
    if not user:
        result = await mongo.db.users.insert_one({"name": "Alex Morgan", "email": email, "password_hash": hash_password("RecallDemo123!"), "created_at": datetime.now(timezone.utc)})
        user = await mongo.db.users.find_one({"_id": result.inserted_id})
    workspace = await mongo.db.workspaces.find_one({"owner_id": str(user["_id"]), "name": "Acme Studio"})
    if not workspace:
        result = await mongo.db.workspaces.insert_one({"name": "Acme Studio", "owner_id": str(user["_id"]), "created_at": datetime.now(timezone.utc)})
        workspace = await mongo.db.workspaces.find_one({"_id": result.inserted_id})
    wid = str(workspace["_id"])
    if not await mongo.db.memberships.find_one({"workspace_id": wid, "user_id": str(user["_id"])}):
        await mongo.db.memberships.insert_one({"workspace_id": wid, "user_id": str(user["_id"]), "role": "owner", "joined_at": datetime.now(timezone.utc)})
    names = ["Product & Strategy", "Design System", "Engineering", "Company Decisions", "Marketing"]
    ids = {}
    for name in names:
        await mongo.db.collections.update_one({"workspace_id": wid, "name": name}, {"$setOnInsert": {"description": "Team knowledge and working agreements", "owner_id": str(user["_id"]), "created_at": datetime.now(timezone.utc)}}, upsert=True)
        ids[name] = await mongo.db.collections.find_one({"workspace_id": wid, "name": name})
    if await mongo.db.notes.count_documents({"workspace_id": wid}) == 0:
        for i, title in enumerate(["Product launch strategy", "Design system guidelines", "API architecture decisions", "Customer onboarding research", "Accessibility standards", "Q4 roadmap", "Team meeting notes"]):
            status = "draft" if i in (5, 6) else "published"
            body = f"A concise source of truth for {title.lower()}. This document records the context, decision, and next steps for the team."
            await mongo.db.notes.insert_one({"workspace_id": wid, "title": title, "plain_text_content": body, "content": {"type": "doc", "content": [{"type": "paragraph", "content": [{"type": "text", "text": body}]}]}, "collection_id": str(ids[names[i % len(names)]] ["_id"]), "tags": ["strategy", "team"] if i == 0 else ["guidelines"], "created_by": str(user["_id"]), "owner_id": str(user["_id"]), "status": status, "created_at": datetime.now(timezone.utc) - timedelta(days=15-i), "updated_at": datetime.now(timezone.utc) - timedelta(days=i), "next_review_at": datetime.now(timezone.utc) + timedelta(days=i-2), "last_reviewed_at": None, "published_at": datetime.now(timezone.utc) if status == "published" else None, "related_note_ids": []})
    print("Demo user: demo@recall.local / RecallDemo123!")
    await close()


if __name__ == "__main__":
    asyncio.run(main())
