"""Signing in to Microsoft Graph. Simulator: no sign-in. Real Teams: the app registration (client credentials)."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

SCOPE = ["https://graph.microsoft.com/.default"]


def graph_token(settings) -> Callable[[], Awaitable[str]] | None:
    """An async function giving a fresh Graph token (MSAL caches and renews it), or None in simulator mode."""
    if settings.teams_mode == "sim":
        return None
    import msal

    app = msal.ConfidentialClientApplication(
        settings.client_id, client_credential=settings.client_secret.get_secret_value(),
        authority=f"https://login.microsoftonline.com/{settings.tenant_id}")

    async def token() -> str:
        result = await asyncio.to_thread(app.acquire_token_for_client, scopes=SCOPE)
        if "access_token" not in result:
            raise RuntimeError(f"Graph sign-in failed: {result.get('error')}: {result.get('error_description', '')[:150]}")
        return result["access_token"]

    return token
