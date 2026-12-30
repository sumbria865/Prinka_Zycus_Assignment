from __future__ import annotations

import os
from dataclasses import dataclass

import httpx
from fastapi import HTTPException, Request


@dataclass(frozen=True)
class AuthenticatedUser:
    user_id: str
    email: str | None
    access_token: str | None
    demo: bool = False


def _supabase_settings() -> tuple[str, str]:
    url = os.getenv("SUPABASE_URL", "").rstrip("/")
    anon_key = os.getenv("SUPABASE_ANON_KEY", "")
    return url, anon_key


async def require_user(request: Request) -> AuthenticatedUser:
    authorization = request.headers.get("authorization", "")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        if os.getenv("APP_DEMO_MODE", "").lower() == "true":
            return AuthenticatedUser(
                user_id="local-demo-user",
                email=None,
                access_token=None,
                demo=True,
            )
        raise HTTPException(status_code=401, detail="A valid sign-in session is required.")

    url, anon_key = _supabase_settings()
    if not url or not anon_key:
        raise HTTPException(
            status_code=503,
            detail="Supabase authentication is not configured on the backend.",
        )

    headers = {"apikey": anon_key, "Authorization": f"Bearer {token}"}
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(f"{url}/auth/v1/user", headers=headers)
    except httpx.TimeoutException as error:
        raise HTTPException(status_code=504, detail="Authentication verification timed out.") from error
    except httpx.RequestError as error:
        raise HTTPException(status_code=502, detail="Authentication service is unavailable.") from error

    if response.status_code in {401, 403}:
        raise HTTPException(status_code=401, detail="The sign-in session is invalid or expired.")
    if response.status_code != 200:
        raise HTTPException(status_code=502, detail="Could not verify the sign-in session.")
    user_data = response.json()
    user_id = user_data.get("id")
    if not isinstance(user_id, str) or not user_id:
        raise HTTPException(status_code=401, detail="The sign-in session has no valid user identity.")
    email = user_data.get("email")
    return AuthenticatedUser(
        user_id=user_id,
        email=email if isinstance(email, str) else None,
        access_token=token,
    )
