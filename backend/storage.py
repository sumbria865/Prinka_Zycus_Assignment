from __future__ import annotations

import os
from typing import Any

import httpx
from fastapi import HTTPException

from backend.security import AuthenticatedUser


class SupabaseUserStore:
    """PostgREST access scoped to the user's verified JWT, so database RLS applies."""

    def __init__(self, user: AuthenticatedUser) -> None:
        url = os.getenv("SUPABASE_URL", "").rstrip("/")
        anon_key = os.getenv("SUPABASE_ANON_KEY", "")
        if not url or not anon_key or not user.access_token:
            raise HTTPException(
                status_code=503,
                detail="User-scoped Supabase database access is not configured.",
            )
        self.rest_url = f"{url}/rest/v1"
        self.headers = {
            "apikey": anon_key,
            "Authorization": f"Bearer {user.access_token}",
            "Accept-Profile": "public",
            "Content-Profile": "public",
        }

    async def request(
        self,
        method: str,
        resource: str,
        *,
        params: dict[str, str] | None = None,
        body: Any = None,
        prefer: str | None = None,
    ) -> Any:
        headers = dict(self.headers)
        if prefer:
            headers["Prefer"] = prefer
        try:
            async with httpx.AsyncClient(timeout=20) as client:
                response = await client.request(
                    method,
                    f"{self.rest_url}/{resource}",
                    headers=headers,
                    params=params,
                    json=body,
                )
        except httpx.TimeoutException as error:
            raise HTTPException(status_code=504, detail="Database request timed out.") from error
        except httpx.RequestError as error:
            raise HTTPException(status_code=502, detail="Database service is unavailable.") from error

        if response.status_code in {401, 403}:
            raise HTTPException(
                status_code=403,
                detail="Database access was denied by authentication or row-level security.",
            )
        if response.status_code >= 500:
            raise HTTPException(status_code=502, detail="The database could not complete the request.")
        if response.status_code == 404:
            try:
                error_body = response.json()
            except ValueError:
                error_body = {}
            if isinstance(error_body, dict) and error_body.get("code") == "PGRST205":
                raise HTTPException(
                    status_code=503,
                    detail=(
                        "Supabase is missing a required table or its schema cache is stale. "
                        "Apply the initial database migration and retry."
                    ),
                )
        if response.status_code >= 400:
            raise HTTPException(status_code=422, detail="The database rejected the requested data.")
        if response.status_code == 204 or not response.content:
            return None
        return response.json()
