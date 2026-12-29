"""Railway credit balance for the admin panel, read from Railway's GraphQL API."""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timezone
from typing import Any

import httpx

log = logging.getLogger("bot")

API_URL = "https://backboard.railway.com/graphql/v2"
# Railway sits behind Cloudflare, which refuses requests without a browser-like
# User-Agent (error 1010).
USER_AGENT = "Mozilla/5.0 (compatible; KLSAdmin/1.0)"
CACHE_SECONDS = 300
ERROR_CACHE_SECONDS = 60
TIMEOUT_SECONDS = 15

PROJECTS_QUERY = "query { projects { edges { node { workspaceId } } } }"
ACCOUNT_WORKSPACES_QUERY = "query { me { workspaces { id name } } }"
BILLING_QUERY = (
    "query($workspaceId: String!) { workspace(workspaceId: $workspaceId) { "
    "name customer { creditBalance currentUsage "
    "usageLimit { hardLimit softLimit } billingPeriod { start end } } } }"
)
BILLING_MIN_QUERY = (
    "query($workspaceId: String!) { workspace(workspaceId: $workspaceId) { "
    "name customer { creditBalance currentUsage } } }"
)


class RailwayError(Exception):
    """Railway's API could not supply the billing figures."""


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


class RailwayBilling:
    """Fetches and caches the workspace credit balance for the panel."""

    def __init__(self, token: str | None, workspace_id: str | None = None) -> None:
        self.token = (token or "").strip()
        self.workspace_id = (workspace_id or "").strip() or None
        self._lock = asyncio.Lock()
        self._data: dict[str, Any] | None = None
        self._fetched_at = 0.0
        self._workspace_ids: list[str] = []

    @property
    def configured(self) -> bool:
        return bool(self.token)

    def stale(self) -> bool:
        """True when the cached figures are old enough to fetch again."""
        if not self.configured:
            return False
        if self._data is None:
            return True
        ttl = CACHE_SECONDS if self._data.get("ok") else ERROR_CACHE_SECONDS
        return time.time() - self._fetched_at >= ttl

    def snapshot(self) -> dict[str, Any]:
        """The last fetched figures, without touching the network."""
        if not self.configured:
            return {"configured": False, "ok": False}
        if self._data is None:
            return {"configured": True, "ok": False, "pending": True}
        return dict(self._data)

    async def refresh(self, force: bool = False) -> dict[str, Any]:
        """Fetch fresh figures unless the cache is still recent."""
        if not self.configured:
            return self.snapshot()
        if not force and not self.stale():
            return self.snapshot()
        async with self._lock:
            if not force and not self.stale():
                return self.snapshot()
            data = await self._fetch()
            self._data = data
            self._fetched_at = time.time()
            return dict(data)

    async def _fetch(self) -> dict[str, Any]:
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        }
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
                ids = await self._workspace_ids_for(client, headers)
                if not ids:
                    return self._error("No Railway workspace found for this token")
                workspaces = []
                for workspace_id in ids:
                    entry = await self._workspace_billing(client, headers, workspace_id)
                    if entry is None:
                        return self._error("Railway API returned invalid data")
                    workspaces.append(entry)
        except RailwayError as exc:
            return self._error(str(exc))
        except httpx.HTTPError:
            log.info("railway billing request failed", exc_info=True)
            return self._error("Could not reach Railway API")
        except Exception:
            log.exception("railway billing failed")
            return self._error("Railway API request failed")

        credits = [row["credit"] for row in workspaces if row["credit"] is not None]
        usages = [row["usage"] for row in workspaces if row["usage"] is not None]
        names = [row["name"] for row in workspaces if row["name"]]
        ends = [row["period_end"] for row in workspaces if row["period_end"]]
        return {
            "configured": True,
            "ok": True,
            "credit": round(sum(credits), 2) if credits else None,
            "usage": round(sum(usages), 2) if usages else None,
            "workspaces": names,
            "period_end": max(ends) if ends else "",
            "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }

    async def _workspace_ids_for(
        self, client: httpx.AsyncClient, headers: dict[str, str]
    ) -> list[str]:
        if self._workspace_ids:
            return list(self._workspace_ids)
        if self.workspace_id:
            self._workspace_ids = [self.workspace_id]
            return list(self._workspace_ids)
        data = await self._graphql(client, headers, PROJECTS_QUERY)
        ids: list[str] = []
        projects = data.get("projects") or {}
        for edge in projects.get("edges") or []:
            node = (edge or {}).get("node") or {}
            workspace_id = node.get("workspaceId")
            if workspace_id and str(workspace_id) not in ids:
                ids.append(str(workspace_id))
        if not ids:
            # Account tokens see their workspaces even without projects.
            try:
                data = await self._graphql(client, headers, ACCOUNT_WORKSPACES_QUERY)
            except RailwayError:
                data = {}
            me = data.get("me") or {}
            for workspace in me.get("workspaces") or []:
                workspace_id = (workspace or {}).get("id")
                if workspace_id and str(workspace_id) not in ids:
                    ids.append(str(workspace_id))
        if ids:
            self._workspace_ids = ids
        return ids

    async def _workspace_billing(
        self, client: httpx.AsyncClient, headers: dict[str, str], workspace_id: str
    ) -> dict[str, Any] | None:
        variables = {"workspaceId": workspace_id}
        try:
            data = await self._graphql(client, headers, BILLING_QUERY, variables)
        except RailwayError as exc:
            if "Cannot query field" not in str(exc):
                raise
            data = await self._graphql(client, headers, BILLING_MIN_QUERY, variables)
        workspace = data.get("workspace")
        if not isinstance(workspace, dict):
            return None
        customer = workspace.get("customer") or {}
        period = customer.get("billingPeriod") or {}
        return {
            "id": workspace_id,
            "name": str(workspace.get("name") or ""),
            "credit": _number(customer.get("creditBalance")),
            "usage": _number(customer.get("currentUsage")),
            "period_end": str(period.get("end") or ""),
        }

    async def _graphql(
        self,
        client: httpx.AsyncClient,
        headers: dict[str, str],
        query: str,
        variables: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        response = await client.post(
            API_URL, json={"query": query, "variables": variables or {}}, headers=headers
        )
        if response.status_code in (401, 403):
            raise RailwayError("Railway rejected the token")
        try:
            body = response.json()
        except ValueError:
            body = None
        if not isinstance(body, dict):
            raise RailwayError(
                f"Railway API request failed (HTTP {response.status_code})"
            )
        errors = body.get("errors")
        if errors:
            message = ""
            if isinstance(errors, list) and errors and isinstance(errors[0], dict):
                message = str(errors[0].get("message") or "")
            if "not authorized" in message.lower():
                raise RailwayError("Railway rejected the token")
            raise RailwayError(message[:200] or "Railway API returned an error")
        data = body.get("data")
        if not isinstance(data, dict):
            raise RailwayError("Railway API returned invalid data")
        return data

    @staticmethod
    def _error(message: str) -> dict[str, Any]:
        return {
            "configured": True,
            "ok": False,
            "message": message,
            "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
