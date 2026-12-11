from typing import Any

import httpx
from clerk_backend_api import AuthenticateRequestOptions, authenticate_request
from fastapi import HTTPException, Request

from app.core.config import settings


def verify_clerk_session(request: Request) -> dict[str, Any]:
    if not settings.clerk_secret_key:
        raise HTTPException(503, "Clerk authentication is not configured")

    result = authenticate_request(
        request,
        AuthenticateRequestOptions(
            secret_key=settings.clerk_secret_key,
            authorized_parties=settings.clerk_authorized_party_list,
            accepts_token=["session_token"],
        ),
    )
    if not result.is_signed_in or not result.payload:
        reason = result.reason.name if result.reason else "unauthorized"
        raise HTTPException(401, f"Invalid Clerk session: {reason}", headers={"WWW-Authenticate": "Bearer"})
    return result.payload


async def fetch_clerk_user(clerk_user_id: str) -> dict[str, Any]:
    url = f"https://api.clerk.com/v1/users/{clerk_user_id}"
    headers = {"Authorization": f"Bearer {settings.clerk_secret_key}"}
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            response = await client.get(url, headers=headers)
            response.raise_for_status()
    except httpx.HTTPError as exc:
        raise HTTPException(502, "Could not load the Clerk user profile") from exc
    return response.json()


async def create_clerk_invitation(email: str, metadata: dict[str, str]) -> dict[str, Any]:
    if not settings.clerk_secret_key:
        raise HTTPException(503, "Clerk authentication is not configured")

    try:
        async with httpx.AsyncClient(timeout=12) as client:
            response = await client.post(
                "https://api.clerk.com/v1/invitations",
                headers={"Authorization": f"Bearer {settings.clerk_secret_key}"},
                json={
                    "email_address": email,
                    "redirect_url": f"{settings.frontend_url.rstrip('/')}/sign-up",
                    "public_metadata": metadata,
                    "ignore_existing": True,
                },
            )
    except httpx.HTTPError as exc:
        raise HTTPException(502, "Could not contact Clerk to send the invitation") from exc

    if response.status_code == 429:
        raise HTTPException(429, "Clerk invitation limit reached. Try again later.")
    if response.status_code in (401, 403):
        raise HTTPException(503, "Clerk rejected the backend secret key. Check CLERK_SECRET_KEY.")
    if response.status_code >= 400:
        detail = "Clerk could not create this invitation. Check the email and existing invitations."
        try:
            errors = response.json().get("errors", [])
            if errors and errors[0].get("code") in {"form_identifier_exists", "duplicate_record"}:
                detail = "An active Clerk invitation already exists for this email address."
        except (ValueError, AttributeError, IndexError):
            pass
        raise HTTPException(409 if response.status_code in (400, 409, 422) else 502, detail)
    return response.json()


async def revoke_clerk_invitation(invitation_id: str) -> None:
    if not settings.clerk_secret_key:
        raise HTTPException(503, "Clerk authentication is not configured")

    try:
        async with httpx.AsyncClient(timeout=12) as client:
            response = await client.post(
                f"https://api.clerk.com/v1/invitations/{invitation_id}/revoke",
                headers={"Authorization": f"Bearer {settings.clerk_secret_key}"},
            )
    except httpx.HTTPError as exc:
        raise HTTPException(502, "Could not contact Clerk to revoke the invitation") from exc

    if response.status_code in (401, 403):
        raise HTTPException(503, "Clerk rejected the backend secret key. Check CLERK_SECRET_KEY.")
    if response.status_code >= 400:
        raise HTTPException(409, "This invitation is no longer active in Clerk.")
