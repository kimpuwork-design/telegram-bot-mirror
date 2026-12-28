"""Password-protected web admin panel served beside the bot."""

from __future__ import annotations

import base64
import hmac
import json
import logging
from pathlib import Path
from typing import Any

from aiohttp import web

PAGE_PATH = Path(__file__).with_name("admin.html")
log = logging.getLogger("bot")


class AdminProvider:
    """Everything the panel needs from the bot, supplied as callables."""

    state: Any
    set_plan: Any
    set_free_limit: Any
    promo_add: Any
    promo_del: Any
    decide_payment: Any

    def __init__(self, **methods: Any) -> None:
        for name in (
            "state",
            "set_plan",
            "set_free_limit",
            "promo_add",
            "promo_del",
            "decide_payment",
        ):
            if name not in methods:
                raise ValueError(f"missing admin provider method: {name}")
            setattr(self, name, methods[name])


def _authorized(request: web.Request, password: str) -> bool:
    header = request.headers.get("Authorization", "")
    if not header.startswith("Basic "):
        return False
    try:
        raw = base64.b64decode(header[6:].strip()).decode("utf-8")
    except (ValueError, UnicodeDecodeError):
        return False
    _user, _, given = raw.partition(":")
    return hmac.compare_digest(given, password)


async def _read_json(request: web.Request) -> dict | None:
    try:
        text = await request.text()
        body = json.loads(text) if text else None
    except (ValueError, UnicodeDecodeError):
        return None
    return body if isinstance(body, dict) else None


def _result(ok: bool, message: str) -> web.Response:
    return web.json_response(
        {"ok": ok, "message": message}, status=200 if ok else 400
    )


def make_app(provider: AdminProvider, password: str) -> web.Application:
    app = web.Application()

    @web.middleware
    async def auth_middleware(
        request: web.Request, handler: Any
    ) -> web.StreamResponse:
        if not _authorized(request, password):
            return web.Response(
                status=401,
                text="Login required",
                headers={
                    "WWW-Authenticate": 'Basic realm="KLS Admin", charset="UTF-8"'
                },
            )
        return await handler(request)

    app.middlewares.append(auth_middleware)

    async def index(request: web.Request) -> web.StreamResponse:
        try:
            html = PAGE_PATH.read_text(encoding="utf-8")
        except OSError:
            return web.Response(status=500, text="admin.html is missing")
        return web.Response(text=html, content_type="text/html")

    async def state(request: web.Request) -> web.StreamResponse:
        return web.json_response({"ok": True, "data": provider.state()})

    async def set_plan(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        changes: dict[str, Any] = {}
        for name in ("days", "month_limit", "price_ks"):
            value = body.get(name)
            if value is None or value == "":
                continue
            try:
                changes[name] = int(value)
            except (TypeError, ValueError):
                return _result(False, f"{name} must be a whole number")
        price_usdt = body.get("price_usdt")
        if price_usdt not in (None, ""):
            changes["price_usdt"] = str(price_usdt).strip()
        ok, message = await provider.set_plan(str(body.get("key", "")), changes)
        return _result(ok, message)

    async def set_free_limit(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        try:
            limit = int(body.get("limit", ""))
        except (TypeError, ValueError):
            return _result(False, "limit must be a whole number")
        ok, message = await provider.set_free_limit(limit)
        return _result(ok, message)

    async def promo_add(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        try:
            percent = int(body.get("percent", ""))
        except (TypeError, ValueError):
            return _result(False, "percent must be a whole number")
        ok, message = await provider.promo_add(str(body.get("code", "")), percent)
        return _result(ok, message)

    async def promo_del(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        ok, message = await provider.promo_del(str(body.get("code", "")))
        return _result(ok, message)

    async def decide_payment(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        ok, message = await provider.decide_payment(
            str(body.get("token", "")), str(body.get("action", ""))
        )
        return _result(ok, message)

    app.router.add_get("/", index)
    app.router.add_get("/api/state", state)
    app.router.add_post("/api/plan", set_plan)
    app.router.add_post("/api/free", set_free_limit)
    app.router.add_post("/api/promos/add", promo_add)
    app.router.add_post("/api/promos/del", promo_del)
    app.router.add_post("/api/payments/decide", decide_payment)
    return app


async def start_web(
    provider: AdminProvider, password: str, port: int
) -> web.AppRunner:
    """Start the admin panel in the background and return its runner."""
    app = make_app(provider, password)
    runner = web.AppRunner(app, access_log=None)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    log.info("admin panel listening on port %d", port)
    return runner
