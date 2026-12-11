from datetime import datetime, timezone
from typing import Any
import re
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pymongo.errors import DuplicateKeyError
from starlette.concurrency import run_in_threadpool
from app.core.config import settings
from app.core.clerk_auth import create_clerk_invitation, fetch_clerk_user, revoke_clerk_invitation, verify_clerk_session
from app.db import mongo
from app.schemas import NoteIn, CollectionIn, WorkspaceInvitationIn

router = APIRouter(prefix="/api/v1")
def oid(value: str) -> ObjectId:
    if not ObjectId.is_valid(value):
        raise HTTPException(404, "Resource not found")
    return ObjectId(value)


def clean(doc: dict | None) -> dict | None:
    if doc is None:
        return None
    result = dict(doc)
    result["id"] = str(result.pop("_id"))
    for key, value in list(result.items()):
        if isinstance(value, ObjectId):
            result[key] = str(value)
    return result


async def current_user(request: Request) -> dict:
    claims = await run_in_threadpool(verify_clerk_session, request)
    clerk_user_id = claims.get("sub")
    if not clerk_user_id:
        raise HTTPException(401, "Clerk session is missing a user ID")

    user = await mongo.db.users.find_one({"clerk_id": clerk_user_id})
    profile = None
    if not user:
        profile = await fetch_clerk_user(clerk_user_id)
        primary_id = profile.get("primary_email_address_id")
        primary_email = next((row for row in profile.get("email_addresses", []) if row.get("id") == primary_id), None)
        if not primary_email or primary_email.get("verification", {}).get("status") != "verified":
            raise HTTPException(403, "Verify a primary email address in Clerk before using Recall")

        email = primary_email["email_address"].strip().lower()
        name = " ".join(part for part in (profile.get("first_name"), profile.get("last_name")) if part).strip()
        name = name or email.split("@", 1)[0]
        user = await mongo.db.users.find_one({"email": email})
        if user and user.get("clerk_id") not in (None, clerk_user_id):
            raise HTTPException(409, "This email is already linked to a different Clerk account")
        if user:
            await mongo.db.users.update_one(
                {"_id": user["_id"]},
                {"$set": {"clerk_id": clerk_user_id, "name": name, "email": email}},
            )
            user = await mongo.db.users.find_one({"_id": user["_id"]})
        else:
            try:
                result = await mongo.db.users.insert_one(
                    {"clerk_id": clerk_user_id, "name": name, "email": email, "created_at": datetime.now(timezone.utc)}
                )
                user = await mongo.db.users.find_one({"_id": result.inserted_id})
            except DuplicateKeyError:
                user = await mongo.db.users.find_one({"clerk_id": clerk_user_id})
                if not user:
                    raise HTTPException(409, "A Recall account already exists for this email")

    user_id = str(user["_id"])
    existing_membership = await mongo.db.memberships.find_one({"user_id": user_id})
    should_check_invitation = not existing_membership or request.url.path.rstrip("/").endswith("/auth/me")
    pending_invitations = []
    if should_check_invitation:
        pending_invitations = await mongo.db.workspace_invitations.find(
            {"email": user["email"], "status": "pending"}
        ).to_list(length=100)
    if pending_invitations:
        if profile is None:
            profile = await fetch_clerk_user(clerk_user_id)
        metadata = profile.get("public_metadata") or {}
        invitation_key = metadata.get("recall_invitation_id")
        pending_invitation = next(
            (item for item in pending_invitations if str(item["_id"]) == invitation_key),
            None,
        )
    else:
        pending_invitation = None
    if pending_invitation:
        metadata = profile.get("public_metadata") or {}
        invitation_matches = (
            metadata.get("recall_invitation_id") == str(pending_invitation["_id"])
            and metadata.get("recall_workspace_id") == pending_invitation["workspace_id"]
            and metadata.get("recall_role") == pending_invitation["role"]
        )
        if invitation_matches:
            workspace = await mongo.db.workspaces.find_one({"_id": oid(pending_invitation["workspace_id"])})
            if workspace:
                try:
                    await mongo.db.memberships.update_one(
                        {"workspace_id": pending_invitation["workspace_id"], "user_id": user_id},
                        {"$setOnInsert": {"workspace_id": pending_invitation["workspace_id"], "user_id": user_id, "role": pending_invitation["role"], "joined_at": datetime.now(timezone.utc)}},
                        upsert=True,
                    )
                except DuplicateKeyError:
                    pass
                now = datetime.now(timezone.utc)
                await mongo.db.workspace_invitations.update_one(
                    {"_id": pending_invitation["_id"], "status": "pending"},
                    {"$set": {"status": "accepted", "accepted_by": user_id, "accepted_at": now}},
                )
                await mongo.db.users.update_one({"_id": user["_id"]}, {"$set": {"active_workspace_id": pending_invitation["workspace_id"]}})
                user["active_workspace_id"] = pending_invitation["workspace_id"]

    member = None
    if user.get("active_workspace_id"):
        member = await mongo.db.memberships.find_one({"workspace_id": user["active_workspace_id"], "user_id": user_id})
    if not member:
        member = await mongo.db.memberships.find_one({"user_id": user_id})

    if not member:
        workspace = await mongo.db.workspaces.find_one({"owner_id": user_id})
        if not workspace:
            workspace_name = f"{user['name']}'s workspace"
            try:
                await mongo.db.workspaces.update_one(
                    {"owner_id": user_id, "name": workspace_name},
                    {"$setOnInsert": {"name": workspace_name, "owner_id": user_id, "created_at": datetime.now(timezone.utc)}},
                    upsert=True,
                )
            except DuplicateKeyError:
                pass
            workspace = await mongo.db.workspaces.find_one({"owner_id": user_id})
        workspace_id = str(workspace["_id"])
        try:
            await mongo.db.memberships.update_one(
                {"workspace_id": workspace_id, "user_id": user_id},
                {"$setOnInsert": {"workspace_id": workspace_id, "user_id": user_id, "role": "owner", "joined_at": datetime.now(timezone.utc)}},
                upsert=True,
            )
        except DuplicateKeyError:
            pass
        member = await mongo.db.memberships.find_one({"user_id": user_id})
    if member and user.get("active_workspace_id") != member["workspace_id"]:
        await mongo.db.users.update_one({"_id": user["_id"]}, {"$set": {"active_workspace_id": member["workspace_id"]}})
        user["active_workspace_id"] = member["workspace_id"]

    return {**clean(user), "workspace_id": member["workspace_id"], "role": member["role"]}


def require_write(user: dict) -> None:
    if user["role"] == "viewer":
        raise HTTPException(403, "Your workspace role is read-only")


def require_member_manager(user: dict) -> None:
    if user["role"] not in {"owner", "admin"}:
        raise HTTPException(403, "Only workspace owners and admins can manage members")


@router.get("/auth/me")
async def me(user=Depends(current_user)):
    workspace = await mongo.db.workspaces.find_one({"_id": oid(user["workspace_id"])})
    return {"id": user["id"], "name": user["name"], "email": user["email"], "workspace_id": user["workspace_id"], "workspace_name": workspace["name"] if workspace else "Workspace", "role": user["role"]}


@router.get("/notes")
async def list_notes(status: str | None = None, collection_id: str | None = None, limit: int = Query(50, ge=1, le=100), skip: int = Query(0, ge=0), user=Depends(current_user)):
    query: dict[str, Any] = {"workspace_id": user["workspace_id"]}
    if status in {"draft", "published", "archived"}:
        query["status"] = status
    if collection_id:
        query["collection_id"] = collection_id
    if user["role"] == "viewer":
        query["$or"] = [{"status": "published"}, {"owner_id": user["id"]}]
    rows = await mongo.db.notes.find(query).sort("updated_at", -1).skip(skip).limit(limit).to_list(length=limit)
    return {"items": [clean(row) for row in rows], "total": await mongo.db.notes.count_documents(query), "limit": limit, "skip": skip}


@router.post("/notes", status_code=201)
async def create_note(data: NoteIn, user=Depends(current_user)):
    require_write(user)
    now = datetime.now(timezone.utc)
    note = data.model_dump()
    if note["collection_id"]:
        if not await mongo.db.collections.find_one({"_id": oid(note["collection_id"]), "workspace_id": user["workspace_id"]}):
            raise HTTPException(404, "Collection not found")
    if note["owner_id"] and not await mongo.db.memberships.find_one({"workspace_id": user["workspace_id"], "user_id": note["owner_id"]}):
        raise HTTPException(400, "Note owner must be a workspace member")
    note.update({"workspace_id": user["workspace_id"], "created_by": user["id"], "owner_id": note["owner_id"] or user["id"], "created_at": now, "updated_at": now, "last_reviewed_at": None, "published_at": now if data.status == "published" else None})
    result = await mongo.db.notes.insert_one(note)
    note["_id"] = result.inserted_id
    await mongo.db.revisions.insert_one({"note_id": str(result.inserted_id), "workspace_id": user["workspace_id"], "editor_id": user["id"], "snapshot": note.copy(), "created_at": now, "reason": "Created"})
    return clean(note)


@router.get("/notes/{note_id}")
async def get_note(note_id: str, user=Depends(current_user)):
    note = await mongo.db.notes.find_one({"_id": oid(note_id), "workspace_id": user["workspace_id"]})
    if not note:
        raise HTTPException(404, "Note not found")
    if note["status"] == "draft" and user["role"] == "viewer" and note["owner_id"] != user["id"]:
        raise HTTPException(403, "You cannot view this draft")
    return clean(note)


@router.patch("/notes/{note_id}")
async def update_note(note_id: str, data: NoteIn, user=Depends(current_user)):
    require_write(user)
    note = await mongo.db.notes.find_one({"_id": oid(note_id), "workspace_id": user["workspace_id"]})
    if not note:
        raise HTTPException(404, "Note not found")
    if user["role"] == "editor" and note["owner_id"] != user["id"] and note["created_by"] != user["id"]:
        raise HTTPException(403, "You can edit notes you own")
    updates = data.model_dump()
    if updates["collection_id"] and not await mongo.db.collections.find_one({"_id": oid(updates["collection_id"]), "workspace_id": user["workspace_id"]}):
        raise HTTPException(404, "Collection not found")
    if updates["owner_id"] and not await mongo.db.memberships.find_one({"workspace_id": user["workspace_id"], "user_id": updates["owner_id"]}):
        raise HTTPException(400, "Note owner must be a workspace member")
    now = datetime.now(timezone.utc)
    updates.update({"updated_at": now, "published_at": note.get("published_at") or (now if data.status == "published" else None)})
    await mongo.db.revisions.insert_one({"note_id": note_id, "workspace_id": user["workspace_id"], "editor_id": user["id"], "snapshot": note.copy(), "created_at": now, "reason": "Before edit"})
    await mongo.db.notes.update_one({"_id": note["_id"]}, {"$set": updates})
    return clean(await mongo.db.notes.find_one({"_id": note["_id"]}))


@router.delete("/notes/{note_id}")
async def delete_note(note_id: str, user=Depends(current_user)):
    require_write(user)
    note = await mongo.db.notes.find_one({"_id": oid(note_id), "workspace_id": user["workspace_id"]})
    if not note:
        raise HTTPException(404, "Note not found")
    if user["role"] == "editor" and note["owner_id"] != user["id"] and note["created_by"] != user["id"]:
        raise HTTPException(403, "You can delete notes you own")
    result = await mongo.db.notes.delete_one({"_id": note["_id"], "workspace_id": user["workspace_id"]})
    if not result.deleted_count:
        raise HTTPException(404, "Note not found")
    await mongo.db.revisions.delete_many({"note_id": note_id, "workspace_id": user["workspace_id"]})
    return {"ok": True}


@router.post("/notes/{note_id}/publish")
async def publish(note_id: str, user=Depends(current_user)):
    require_write(user)
    note = await mongo.db.notes.find_one({"_id": oid(note_id), "workspace_id": user["workspace_id"]})
    if not note:
        raise HTTPException(404, "Note not found")
    if user["role"] == "editor" and note["owner_id"] != user["id"] and note["created_by"] != user["id"]:
        raise HTTPException(403, "You can publish notes you own")
    now = datetime.now(timezone.utc)
    result = await mongo.db.notes.update_one({"_id": oid(note_id), "workspace_id": user["workspace_id"]}, {"$set": {"status": "published", "published_at": now, "updated_at": now}})
    if not result.matched_count:
        raise HTTPException(404, "Note not found")
    return clean(await mongo.db.notes.find_one({"_id": oid(note_id)}))


@router.post("/notes/{note_id}/archive")
async def archive(note_id: str, user=Depends(current_user)):
    require_write(user)
    note = await mongo.db.notes.find_one({"_id": oid(note_id), "workspace_id": user["workspace_id"]})
    if not note:
        raise HTTPException(404, "Note not found")
    if user["role"] == "editor" and note["owner_id"] != user["id"] and note["created_by"] != user["id"]:
        raise HTTPException(403, "You can archive notes you own")
    result = await mongo.db.notes.update_one({"_id": oid(note_id), "workspace_id": user["workspace_id"]}, {"$set": {"status": "archived", "updated_at": datetime.now(timezone.utc)}})
    if not result.matched_count:
        raise HTTPException(404, "Note not found")
    return {"ok": True}


@router.post("/notes/{note_id}/restore")
async def restore(note_id: str, user=Depends(current_user)):
    require_write(user)
    result = await mongo.db.notes.update_one({"_id": oid(note_id), "workspace_id": user["workspace_id"], "status": "archived"}, {"$set": {"status": "draft", "updated_at": datetime.now(timezone.utc)}})
    if not result.matched_count:
        raise HTTPException(404, "Archived note not found")
    return {"ok": True}


@router.get("/search")
async def search(q: str = Query(min_length=1, max_length=200), status: str | None = None, collection_id: str | None = None, limit: int = Query(20, ge=1, le=50), skip: int = Query(0, ge=0), user=Depends(current_user)):
    query_filter: dict[str, Any] = {"workspace_id": user["workspace_id"]}
    if status in {"draft", "published", "archived"}:
        query_filter["status"] = status
    if collection_id:
        query_filter["collection_id"] = collection_id
    if user["role"] == "viewer":
        query_filter["$and"] = [{"$or": [{"status": "published"}, {"owner_id": user["id"]}]}]
    if settings.atlas_search_enabled:
        pipeline = [{"$search": {"index": "recall_notes", "compound": {"filter": [{"equals": {"path": "workspace_id", "value": user["workspace_id"]}}], "should": [{"text": {"query": q, "path": "title", "score": {"boost": {"value": 5}}}}, {"text": {"query": q, "path": ["plain_text_content", "tags"], "fuzzy": {"maxEdits": 1}}}], "minimumShouldMatch": 1}}}, {"$match": query_filter}, {"$skip": skip}, {"$limit": limit}, {"$project": {"title": 1, "plain_text_content": 1, "tags": 1, "status": 1, "owner_id": 1, "collection_id": 1, "updated_at": 1, "score": {"$meta": "searchScore"}}}]
        rows = await mongo.db.notes.aggregate(pipeline).to_list(length=limit)
    else:
        # Local-only fallback; production should use Atlas Search for relevance and typo tolerance.
        safe = re.escape(q)
        query_filter.setdefault("$and", []).append({"$or": [{"title": {"$regex": safe, "$options": "i"}}, {"plain_text_content": {"$regex": safe, "$options": "i"}}, {"tags": {"$regex": safe, "$options": "i"}}]})
        rows = await mongo.db.notes.find(query_filter).sort("updated_at", -1).skip(skip).limit(limit).to_list(length=limit)
    return {"items": [clean(row) for row in rows], "query": q, "skip": skip, "limit": limit}


@router.get("/search/suggestions")
async def suggestions(q: str = Query(min_length=1, max_length=100), user=Depends(current_user)):
    rows = await mongo.db.notes.find({"workspace_id": user["workspace_id"], "title": {"$regex": "^" + re.escape(q), "$options": "i"}, "status": {"$ne": "archived"}}, {"title": 1}).limit(8).to_list(length=8)
    return {"items": [clean(x) for x in rows]}


@router.get("/collections")
async def list_collections(user=Depends(current_user)):
    rows = await mongo.db.collections.find({"workspace_id": user["workspace_id"]}).sort("name", 1).to_list(length=200)
    out = []
    for row in rows:
        item = clean(row)
        count_filter = {"workspace_id": user["workspace_id"], "collection_id": item["id"], "status": {"$ne": "archived"}}
        if user["role"] == "viewer":
            count_filter["$or"] = [{"status": "published"}, {"owner_id": user["id"]}]
        item["note_count"] = await mongo.db.notes.count_documents(count_filter)
        out.append(item)
    return {"items": out}


@router.post("/collections", status_code=201)
async def create_collection(data: CollectionIn, user=Depends(current_user)):
    require_write(user)
    now = datetime.now(timezone.utc)
    doc = {**data.model_dump(), "workspace_id": user["workspace_id"], "owner_id": user["id"], "created_at": now, "updated_at": now}
    try:
        result = await mongo.db.collections.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(409, "A collection with this name already exists")
    doc["_id"] = result.inserted_id
    return clean(doc)


@router.patch("/collections/{collection_id}")
async def update_collection(collection_id: str, data: CollectionIn, user=Depends(current_user)):
    require_write(user)
    result = await mongo.db.collections.update_one({"_id": oid(collection_id), "workspace_id": user["workspace_id"]}, {"$set": {**data.model_dump(), "updated_at": datetime.now(timezone.utc)}})
    if not result.matched_count:
        raise HTTPException(404, "Collection not found")
    return clean(await mongo.db.collections.find_one({"_id": oid(collection_id)}))


@router.delete("/collections/{collection_id}")
async def delete_collection(collection_id: str, user=Depends(current_user)):
    require_write(user)
    result = await mongo.db.collections.delete_one({"_id": oid(collection_id), "workspace_id": user["workspace_id"]})
    if not result.deleted_count:
        raise HTTPException(404, "Collection not found")
    await mongo.db.notes.update_many({"workspace_id": user["workspace_id"], "collection_id": collection_id}, {"$set": {"collection_id": None}})
    return {"ok": True}


@router.get("/notes/{note_id}/revisions")
async def revisions(note_id: str, user=Depends(current_user)):
    note = await mongo.db.notes.find_one({"_id": oid(note_id), "workspace_id": user["workspace_id"]}, {"_id": 1, "status": 1, "owner_id": 1})
    if not note:
        raise HTTPException(404, "Note not found")
    if user["role"] == "viewer" and note["status"] == "draft" and note["owner_id"] != user["id"]:
        raise HTTPException(403, "You cannot view this draft history")
    rows = await mongo.db.revisions.find({"note_id": note_id, "workspace_id": user["workspace_id"]}).sort("created_at", -1).limit(100).to_list(length=100)
    for row in rows:
        row.pop("snapshot", None)
    return {"items": [clean(row) for row in rows]}


@router.get("/notes/{note_id}/revisions/{revision_id}")
async def get_revision(note_id: str, revision_id: str, user=Depends(current_user)):
    note = await mongo.db.notes.find_one({"_id": oid(note_id), "workspace_id": user["workspace_id"]}, {"status": 1, "owner_id": 1})
    if not note:
        raise HTTPException(404, "Note not found")
    if user["role"] == "viewer" and note["status"] == "draft" and note["owner_id"] != user["id"]:
        raise HTTPException(403, "You cannot view this draft history")
    revision = await mongo.db.revisions.find_one({"_id": oid(revision_id), "note_id": note_id, "workspace_id": user["workspace_id"]})
    if not revision:
        raise HTTPException(404, "Revision not found")
    return clean(revision)


@router.post("/notes/{note_id}/revisions/compare")
async def compare_revisions(note_id: str, payload: dict[str, Any], user=Depends(current_user)):
    note = await mongo.db.notes.find_one({"_id": oid(note_id), "workspace_id": user["workspace_id"]}, {"status": 1, "owner_id": 1})
    if not note:
        raise HTTPException(404, "Note not found")
    if user["role"] == "viewer" and note["status"] == "draft" and note["owner_id"] != user["id"]:
        raise HTTPException(403, "You cannot view this draft history")
    ids = payload.get("revision_ids", [])
    if len(ids) != 2:
        raise HTTPException(422, "Provide two revision_ids")
    rows = await mongo.db.revisions.find({"_id": {"$in": [oid(value) for value in ids]}, "note_id": note_id, "workspace_id": user["workspace_id"]}).to_list(length=2)
    if len(rows) != 2:
        raise HTTPException(404, "Revision not found")
    return {"revisions": [clean(row) for row in rows]}


@router.post("/notes/{note_id}/revisions/{revision_id}/restore")
async def restore_revision(note_id: str, revision_id: str, user=Depends(current_user)):
    require_write(user)
    note = await mongo.db.notes.find_one({"_id": oid(note_id), "workspace_id": user["workspace_id"]})
    revision = await mongo.db.revisions.find_one({"_id": oid(revision_id), "note_id": note_id, "workspace_id": user["workspace_id"]})
    if not note or not revision:
        raise HTTPException(404, "Note or revision not found")
    if user["role"] == "editor" and note["owner_id"] != user["id"] and note["created_by"] != user["id"]:
        raise HTTPException(403, "You can restore versions of notes you own")
    now = datetime.now(timezone.utc)
    await mongo.db.revisions.insert_one({"note_id": note_id, "workspace_id": user["workspace_id"], "editor_id": user["id"], "snapshot": note.copy(), "created_at": now, "reason": "Before restore"})
    snapshot = revision["snapshot"]
    fields = ("title", "content", "plain_text_content", "collection_id", "tags", "owner_id", "next_review_at", "related_note_ids", "status")
    updates = {key: snapshot[key] for key in fields if key in snapshot}
    updates["updated_at"] = now
    await mongo.db.notes.update_one({"_id": note["_id"], "workspace_id": user["workspace_id"]}, {"$set": updates})
    return clean(await mongo.db.notes.find_one({"_id": note["_id"]}))


@router.get("/notes/{note_id}/related")
async def related_notes(note_id: str, user=Depends(current_user)):
    note = await mongo.db.notes.find_one({"_id": oid(note_id), "workspace_id": user["workspace_id"]})
    if not note:
        raise HTTPException(404, "Note not found")
    ids = [oid(value) for value in note.get("related_note_ids", []) if ObjectId.is_valid(value)]
    visibility = {"workspace_id": user["workspace_id"], "_id": {"$in": ids}}
    if user["role"] == "viewer":
        visibility["$or"] = [{"status": "published"}, {"owner_id": user["id"]}]
    rows = await mongo.db.notes.find(visibility).to_list(length=100)
    return {"items": [clean(row) for row in rows]}


@router.post("/notes/{note_id}/related", status_code=200)
async def add_related(note_id: str, payload: dict[str, str], user=Depends(current_user)):
    require_write(user)
    related_id = payload.get("related_id", "")
    note = await mongo.db.notes.find_one({"_id": oid(note_id), "workspace_id": user["workspace_id"]})
    related = await mongo.db.notes.find_one({"_id": oid(related_id), "workspace_id": user["workspace_id"]})
    if not note or not related:
        raise HTTPException(404, "Note not found")
    await mongo.db.notes.update_one({"_id": note["_id"]}, {"$addToSet": {"related_note_ids": related_id}, "$set": {"updated_at": datetime.now(timezone.utc)}})
    return {"ok": True}


@router.delete("/notes/{note_id}/related/{related_id}")
async def remove_related(note_id: str, related_id: str, user=Depends(current_user)):
    require_write(user)
    result = await mongo.db.notes.update_one({"_id": oid(note_id), "workspace_id": user["workspace_id"]}, {"$pull": {"related_note_ids": related_id}, "$set": {"updated_at": datetime.now(timezone.utc)}})
    if not result.matched_count:
        raise HTTPException(404, "Note not found")
    return {"ok": True}


@router.get("/notes/{note_id}/backlinks")
async def backlinks(note_id: str, user=Depends(current_user)):
    if not await mongo.db.notes.find_one({"_id": oid(note_id), "workspace_id": user["workspace_id"]}, {"_id": 1}):
        raise HTTPException(404, "Note not found")
    query: dict[str, Any] = {"workspace_id": user["workspace_id"], "related_note_ids": note_id}
    if user["role"] == "viewer":
        query["$or"] = [{"status": "published"}, {"owner_id": user["id"]}]
    rows = await mongo.db.notes.find(query).limit(100).to_list(length=100)
    return {"items": [clean(row) for row in rows]}


@router.get("/reviews/due")
async def reviews_due(user=Depends(current_user)):
    now = datetime.now(timezone.utc)
    rows = await mongo.db.notes.find({"workspace_id": user["workspace_id"], "status": "published", "next_review_at": {"$lte": now}}).sort("next_review_at", 1).limit(100).to_list(length=100)
    return {"items": [clean(row) for row in rows]}


@router.post("/notes/{note_id}/review")
async def mark_reviewed(note_id: str, user=Depends(current_user)):
    require_write(user)
    now = datetime.now(timezone.utc)
    result = await mongo.db.notes.update_one({"_id": oid(note_id), "workspace_id": user["workspace_id"]}, {"$set": {"last_reviewed_at": now, "updated_at": now}})
    if not result.matched_count:
        raise HTTPException(404, "Note not found")
    return {"ok": True, "last_reviewed_at": now}


@router.get("/workspaces/members")
async def workspace_members(user=Depends(current_user)):
    memberships = await mongo.db.memberships.find({"workspace_id": user["workspace_id"]}).to_list(length=500)
    ids = [oid(m["user_id"]) for m in memberships if ObjectId.is_valid(m["user_id"])]
    users = await mongo.db.users.find({"_id": {"$in": ids}}, {"name": 1, "email": 1}).to_list(length=500)
    by_id = {str(u["_id"]): u for u in users}
    return {"items": [{"id": member["user_id"], "name": by_id.get(member["user_id"], {}).get("name", "Member"), "email": by_id.get(member["user_id"], {}).get("email", ""), "role": member["role"], "joined_at": member.get("joined_at")} for member in memberships]}


@router.get("/workspaces/my-invitations")
async def my_workspace_invitations(user=Depends(current_user)):
    invitations = await mongo.db.workspace_invitations.find(
        {"email": user["email"].strip().lower(), "status": "pending"}
    ).sort("created_at", -1).to_list(length=100)
    workspace_ids = [oid(invitation["workspace_id"]) for invitation in invitations if ObjectId.is_valid(invitation["workspace_id"])]
    workspaces = await mongo.db.workspaces.find({"_id": {"$in": workspace_ids}}, {"name": 1}).to_list(length=100)
    workspace_names = {str(workspace["_id"]): workspace["name"] for workspace in workspaces}
    return {"items": [{"id": str(invitation["_id"]), "email": invitation["email"], "role": invitation["role"], "workspace_name": workspace_names.get(invitation["workspace_id"], "Workspace"), "created_at": invitation["created_at"]} for invitation in invitations]}


@router.post("/workspaces/my-invitations/{invitation_id}/accept")
async def accept_my_workspace_invitation(invitation_id: str, user=Depends(current_user)):
    query = {
        "_id": oid(invitation_id),
        "email": user["email"].strip().lower(),
        "status": "pending",
    }
    invitation = await mongo.db.workspace_invitations.find_one(query)
    if not invitation:
        accepted = await mongo.db.workspace_invitations.find_one(
            {"_id": oid(invitation_id), "accepted_by": user["id"], "status": "accepted"}
        )
        if accepted:
            workspace = await mongo.db.workspaces.find_one({"_id": oid(accepted["workspace_id"])})
            return {"ok": True, "workspace_name": workspace["name"] if workspace else "Workspace"}
        raise HTTPException(404, "Pending invitation not found for this account")

    workspace = await mongo.db.workspaces.find_one({"_id": oid(invitation["workspace_id"])})
    if not workspace:
        raise HTTPException(404, "The invited workspace no longer exists")

    existing = await mongo.db.memberships.find_one(
        {"workspace_id": invitation["workspace_id"], "user_id": user["id"]}
    )
    await revoke_clerk_invitation(invitation["invitation_id"])
    if not existing:
        try:
            await mongo.db.memberships.insert_one(
                {"workspace_id": invitation["workspace_id"], "user_id": user["id"], "role": invitation["role"], "joined_at": datetime.now(timezone.utc)}
            )
        except DuplicateKeyError:
            pass
    await mongo.db.workspace_invitations.update_one(
        {"_id": invitation["_id"], "status": "pending"},
        {"$set": {"status": "accepted", "accepted_by": user["id"], "accepted_at": datetime.now(timezone.utc)}},
    )
    await mongo.db.users.update_one(
        {"_id": oid(user["id"])},
        {"$set": {"active_workspace_id": invitation["workspace_id"]}},
    )
    return {"ok": True, "workspace_name": workspace["name"]}


@router.get("/workspaces/invitations")
async def workspace_invitations(user=Depends(current_user)):
    require_member_manager(user)
    invitations = await mongo.db.workspace_invitations.find(
        {"workspace_id": user["workspace_id"], "status": "pending"}
    ).sort("created_at", -1).to_list(length=200)
    return {"items": [{"id": str(invitation["_id"]), "email": invitation["email"], "role": invitation["role"], "created_at": invitation["created_at"], "status": invitation["status"]} for invitation in invitations]}


@router.post("/workspaces/invitations", status_code=201)
async def invite_workspace_member(payload: WorkspaceInvitationIn, user=Depends(current_user)):
    require_member_manager(user)
    email = str(payload.email).strip().lower()
    if payload.role == "admin" and user["role"] != "owner":
        raise HTTPException(403, "Only the workspace owner can invite an admin")
    if email == user["email"].lower():
        raise HTTPException(409, "You are already a member of this workspace")

    existing_user = await mongo.db.users.find_one({"email": email}, {"_id": 1})
    if existing_user and await mongo.db.memberships.find_one({"workspace_id": user["workspace_id"], "user_id": str(existing_user["_id"])}):
        raise HTTPException(409, "This person is already a workspace member")
    pending = await mongo.db.workspace_invitations.find_one(
        {"workspace_id": user["workspace_id"], "email": email, "status": "pending"}
    )
    if pending:
        raise HTTPException(409, "An invitation is already pending for this email address")

    invitation_id = ObjectId()
    metadata = {
        "recall_invitation_id": str(invitation_id),
        "recall_workspace_id": user["workspace_id"],
        "recall_role": payload.role,
    }
    clerk_invitation = await create_clerk_invitation(email, metadata)
    now = datetime.now(timezone.utc)
    try:
        await mongo.db.workspace_invitations.insert_one(
            {
                "_id": invitation_id,
                "invitation_id": clerk_invitation["id"],
                "workspace_id": user["workspace_id"],
                "email": email,
                "role": payload.role,
                "status": "pending",
                "created_by": user["id"],
                "created_at": now,
            }
        )
    except DuplicateKeyError:
        await revoke_clerk_invitation(clerk_invitation["id"])
        raise HTTPException(409, "An invitation is already pending for this email address")
    except Exception:
        await revoke_clerk_invitation(clerk_invitation["id"])
        raise
    return {"id": str(invitation_id), "email": email, "role": payload.role, "created_at": now, "status": "pending"}


@router.delete("/workspaces/invitations/{invitation_id}", status_code=204)
async def cancel_workspace_invitation(invitation_id: str, user=Depends(current_user)):
    require_member_manager(user)
    invitation = await mongo.db.workspace_invitations.find_one(
        {"_id": oid(invitation_id), "workspace_id": user["workspace_id"], "status": "pending"}
    )
    if not invitation:
        raise HTTPException(404, "Pending invitation not found")
    await revoke_clerk_invitation(invitation["invitation_id"])
    await mongo.db.workspace_invitations.update_one(
        {"_id": invitation["_id"], "status": "pending"},
        {"$set": {"status": "revoked", "revoked_at": datetime.now(timezone.utc)}},
    )
