"""Password-protected web admin panel served beside the bot."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import math
from datetime import date
from pathlib import Path
from typing import Any

from aiohttp import web

PAGE_PATH = Path(__file__).with_name("admin.html")
COOKIE_NAME = "kls_admin"
COOKIE_MAX_AGE = 30 * 24 * 3600
log = logging.getLogger("bot")

PROVIDER_METHODS = (
    "state",
    "set_plan",
    "plan_add",
    "plan_del",
    "set_free_limit",
    "promo_add",
    "promo_del",
    "promo_edit",
    "gift_add",
    "gift_edit",
    "gift_del",
    "decide_payment",
    "payments_csv",
    "slip",
    "user_info",
    "grant_sub",
    "extend_sub",
    "remove_sub",
    "ban_user",
    "unban_user",
    "set_user_settings",
    "set_user_quota",
    "reset_usage",
    "reset_trial",
    "clear_user",
    "set_payment",
    "set_qr",
    "del_qr",
    "set_cookies",
    "del_cookies",
    "set_platforms",
    "set_bot_settings",
    "set_menu_buttons",
    "milestone_add",
    "milestone_del",
    "texts",
    "save_text",
    "reset_text",
    "feedback_reply",
    "feedback_delete",
    "template_add",
    "template_del",
    "logs",
    "jobs",
    "railway",
    "announce",
    "schedule",
    "cancel_schedule",
)


class AdminProvider:
    """Everything the panel needs from the bot, supplied as callables."""

    def __init__(self, **methods: Any) -> None:
        for name in PROVIDER_METHODS:
            if name not in methods:
                raise ValueError(f"missing admin provider method: {name}")
            setattr(self, name, methods[name])


def login_token(password: str) -> str:
    """A bearer token for the mini app link, derived from the admin password."""
    return hmac.new(
        password.encode("utf-8"), b"kls-admin-miniapp", hashlib.sha256
    ).hexdigest()[:32]


def _link_token_ok(request: web.Request, password: str) -> bool:
    query = getattr(request, "query", None) or {}
    given = ""
    if hasattr(query, "get"):
        given = str(query.get("k", "") or "")
    return bool(given) and hmac.compare_digest(given, login_token(password))


def _cookie_ok(request: web.Request, password: str) -> bool:
    cookies = getattr(request, "cookies", None) or {}
    value = ""
    if hasattr(cookies, "get"):
        value = str(cookies.get(COOKIE_NAME, "") or "")
    return bool(value) and hmac.compare_digest(value, login_token(password))


def _authorized(request: web.Request, password: str) -> bool:
    if _cookie_ok(request, password):
        return True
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


def _whole(body: dict, name: str) -> int | None:
    value = body.get(name, "")
    if isinstance(value, bool):
        return None
    if isinstance(value, float):
        if not math.isfinite(value) or not value.is_integer():
            return None
        return int(value)
    try:
        return int(str(value).strip())
    except (TypeError, ValueError, OverflowError):
        return None


def make_app(provider: AdminProvider, password: str) -> web.Application:
    app = web.Application(client_max_size=32 * 1024 * 1024)

    @web.middleware
    async def auth_middleware(
        request: web.Request, handler: Any
    ) -> web.StreamResponse:
        if not _authorized(request, password) and not (
            request.path == "/" and _link_token_ok(request, password)
        ):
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
        if _link_token_ok(request, password):
            return web.Response(
                status=302,
                headers={
                    "Location": "/",
                    "Referrer-Policy": "no-referrer",
                    "X-Content-Type-Options": "nosniff",
                    "Set-Cookie": (
                        f"{COOKIE_NAME}={login_token(password)}; Path=/; "
                        f"Max-Age={COOKIE_MAX_AGE}; HttpOnly; Secure; SameSite=Lax"
                    ),
                },
            )
        try:
            html = PAGE_PATH.read_text(encoding="utf-8")
        except OSError:
            return web.Response(status=500, text="admin.html is missing")
        return web.Response(
            text=html,
            content_type="text/html",
            headers={
                "Referrer-Policy": "no-referrer",
                "X-Content-Type-Options": "nosniff",
            },
        )

    async def state(request: web.Request) -> web.StreamResponse:
        return web.json_response({"ok": True, "data": provider.state()})

    async def logs(request: web.Request) -> web.StreamResponse:
        return web.json_response({"ok": True, "data": provider.logs()})

    async def jobs(request: web.Request) -> web.StreamResponse:
        return web.json_response({"ok": True, "data": provider.jobs()})

    async def railway_refresh(request: web.Request) -> web.StreamResponse:
        return web.json_response({"ok": True, "data": await provider.railway()})

    async def announce(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        ok, message = await provider.announce(
            str(body.get("text", "")),
            str(body.get("kind", "")),
            str(body.get("data_url", "")),
        )
        return _result(ok, message)

    async def schedule(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        ok, message = await provider.schedule(
            str(body.get("text", "")),
            str(body.get("due", "")),
            str(body.get("kind", "")),
            str(body.get("data_url", "")),
        )
        return _result(ok, message)

    async def cancel_schedule(request: web.Request) -> web.StreamResponse:
        ok, message = await provider.cancel_schedule()
        return _result(ok, message)

    async def set_plan(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        changes: dict[str, Any] = {}
        for name in ("days", "month_limit", "price_ks"):
            value = body.get(name)
            if value is None or value == "":
                continue
            number = _whole(body, name)
            if number is None:
                return _result(False, f"{name} must be a whole number")
            changes[name] = number
        price_usdt = body.get("price_usdt")
        if price_usdt not in (None, ""):
            changes["price_usdt"] = str(price_usdt).strip()
        enabled = body.get("enabled")
        if enabled is not None:
            if not isinstance(enabled, bool):
                return _result(False, "enabled must be true or false")
            changes["enabled"] = enabled
        ok, message = await provider.set_plan(str(body.get("key", "")), changes)
        return _result(ok, message)

    async def plan_add(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        days = _whole(body, "days")
        if days is None:
            return _result(False, "days must be a whole number")
        price_ks = _whole(body, "price_ks")
        if price_ks is None:
            return _result(False, "price_ks must be a whole number")
        month_limit: int | None = None
        if str(body.get("month_limit", "")).strip() != "":
            parsed = _whole(body, "month_limit")
            if parsed is None or parsed < 0:
                return _result(False, "month_limit must be a whole number")
            month_limit = parsed or None
        ok, message = await provider.plan_add(
            str(body.get("key", "")),
            str(body.get("name", "")),
            days,
            month_limit,
            price_ks,
            str(body.get("price_usdt", "")),
        )
        return _result(ok, message)

    async def plan_del(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        ok, message = await provider.plan_del(str(body.get("key", "")))
        return _result(ok, message)

    async def set_free_limit(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        limit = _whole(body, "limit")
        if limit is None:
            return _result(False, "limit must be a whole number")
        ok, message = await provider.set_free_limit(limit)
        return _result(ok, message)

    async def promo_add(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        percent = _whole(body, "percent")
        if percent is None:
            return _result(False, "percent must be a whole number")
        uses = 0
        if str(body.get("uses", "")).strip():
            parsed = _whole(body, "uses")
            if parsed is None or parsed < 0:
                return _result(False, "uses must be a whole number")
            uses = parsed
        days = 0
        if str(body.get("days", "")).strip():
            parsed = _whole(body, "days")
            if parsed is None or parsed < 0:
                return _result(False, "days must be a whole number")
            days = parsed
        ok, message = await provider.promo_add(
            str(body.get("code", "")), percent, uses, days
        )
        return _result(ok, message)

    async def promo_edit(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        code = str(body.get("code", "")).strip()
        if not code:
            return _result(False, "code is required")
        remaining: int | None = None
        if str(body.get("remaining", "")).strip() != "":
            parsed = _whole(body, "remaining")
            if parsed is None or parsed < 0:
                return _result(False, "remaining must be a whole number")
            remaining = parsed
        expires = str(body.get("expires", "") or "").strip()
        if expires:
            try:
                date.fromisoformat(expires)
            except ValueError:
                return _result(False, "expires must be YYYY-MM-DD")
        ok, message = await provider.promo_edit(code, remaining, expires)
        return _result(ok, message)

    async def promo_del(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        ok, message = await provider.promo_del(str(body.get("code", "")))
        return _result(ok, message)

    async def gift_add(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        days = _whole(body, "days")
        if days is None or days < 1:
            return _result(False, "days must be a whole number")
        uses: int | None = None
        if str(body.get("uses", "") or "").strip():
            parsed = _whole(body, "uses")
            if parsed is None or parsed < 1:
                return _result(False, "uses must be a whole number")
            uses = parsed
        expires = str(body.get("expires", "") or "").strip()
        if expires:
            try:
                date.fromisoformat(expires)
            except ValueError:
                return _result(False, "expires must be YYYY-MM-DD")
        ok, message = await provider.gift_add(
            str(body.get("code", "")),
            days,
            str(body.get("plan", "")),
            uses,
            expires,
        )
        return _result(ok, message)

    async def gift_edit(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        code = str(body.get("code", "")).strip()
        if not code:
            return _result(False, "code is required")
        days = _whole(body, "days")
        if days is None or days < 1:
            return _result(False, "days must be a whole number")
        remaining: int | None = None
        if str(body.get("remaining", "") or "").strip() != "":
            parsed = _whole(body, "remaining")
            if parsed is None or parsed < 0:
                return _result(False, "remaining must be a whole number")
            remaining = parsed
        expires = str(body.get("expires", "") or "").strip()
        if expires:
            try:
                date.fromisoformat(expires)
            except ValueError:
                return _result(False, "expires must be YYYY-MM-DD")
        ok, message = await provider.gift_edit(
            code, days, str(body.get("plan", "")), remaining, expires
        )
        return _result(ok, message)

    async def gift_del(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        ok, message = await provider.gift_del(str(body.get("code", "")))
        return _result(ok, message)

    async def decide_payment(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        ok, message = await provider.decide_payment(
            str(body.get("token", "")),
            str(body.get("action", "")),
            str(body.get("reason", "")),
        )
        return _result(ok, message)

    async def payments_csv(request: web.Request) -> web.StreamResponse:
        text = await provider.payments_csv()
        return web.Response(
            text=text,
            content_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="payments.csv"'},
        )

    async def payment_slip(request: web.Request) -> web.StreamResponse:
        query = getattr(request, "query", None) or {}
        file_id = str(query.get("file", "") or "") if hasattr(query, "get") else ""
        found = await provider.slip(file_id)
        if not found:
            return web.Response(status=404, text="Slip not found")
        data, content_type = found
        return web.Response(
            body=data,
            content_type=content_type,
            headers={"Cache-Control": "private, max-age=300"},
        )

    async def user_lookup(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        user_id = _whole(body, "user_id")
        if user_id is None or user_id <= 0:
            return _result(False, "user_id must be a whole number")
        info = await provider.user_info(user_id)
        if info is None:
            return _result(False, "User not found")
        return web.json_response({"ok": True, "data": info})

    async def grant_sub(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        user_id = _whole(body, "user_id")
        days = _whole(body, "days")
        plan = str(body.get("plan", "premium"))
        if user_id is None or user_id <= 0:
            return _result(False, "user_id must be a whole number")
        if days is None:
            return _result(False, "days must be a whole number")
        ok, message = await provider.grant_sub(user_id, days, plan)
        return _result(ok, message)

    async def extend_sub(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        user_id = _whole(body, "user_id")
        days = _whole(body, "days")
        if user_id is None or user_id <= 0:
            return _result(False, "user_id must be a whole number")
        if days is None or days <= 0:
            return _result(False, "days must be a whole number")
        ok, message = await provider.extend_sub(user_id, days)
        return _result(ok, message)

    async def remove_sub(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        user_id = _whole(body, "user_id")
        if user_id is None or user_id <= 0:
            return _result(False, "user_id must be a whole number")
        ok, message = await provider.remove_sub(user_id)
        return _result(ok, message)

    async def ban_user(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        user_id = _whole(body, "user_id")
        if user_id is None or user_id <= 0:
            return _result(False, "user_id must be a whole number")
        ok, message = await provider.ban_user(user_id)
        return _result(ok, message)

    async def unban_user(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        user_id = _whole(body, "user_id")
        if user_id is None or user_id <= 0:
            return _result(False, "user_id must be a whole number")
        ok, message = await provider.unban_user(user_id)
        return _result(ok, message)

    async def user_settings(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        user_id = _whole(body, "user_id")
        if user_id is None or user_id <= 0:
            return _result(False, "user_id must be a whole number")
        changes = {
            name: body[name]
            for name in ("language", "quality", "bitrate")
            if name in body and body[name] is not None
        }
        ok, message = await provider.set_user_settings(user_id, changes)
        return _result(ok, message)

    async def user_quota(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        user_id = _whole(body, "user_id")
        if user_id is None or user_id <= 0:
            return _result(False, "user_id must be a whole number")
        raw = body.get("count")
        count: int | None
        if raw in (None, ""):
            count = None
        else:
            count = _whole(body, "count")
            if count is None or count <= 0:
                return _result(False, "count must be a whole number")
        ok, message = await provider.set_user_quota(user_id, count)
        return _result(ok, message)

    async def user_reset_usage(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        user_id = _whole(body, "user_id")
        if user_id is None or user_id <= 0:
            return _result(False, "user_id must be a whole number")
        ok, message = await provider.reset_usage(user_id)
        return _result(ok, message)

    async def user_reset_trial(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        user_id = _whole(body, "user_id")
        if user_id is None or user_id <= 0:
            return _result(False, "user_id must be a whole number")
        ok, message = await provider.reset_trial(user_id)
        return _result(ok, message)

    async def user_clear(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        user_id = _whole(body, "user_id")
        if user_id is None or user_id <= 0:
            return _result(False, "user_id must be a whole number")
        ok, message = await provider.clear_user(user_id)
        return _result(ok, message)

    async def set_payment(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        ok, message = await provider.set_payment(
            str(body.get("key", "")), str(body.get("account", ""))
        )
        return _result(ok, message)

    async def set_qr(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        ok, message = await provider.set_qr(
            str(body.get("method", "")), str(body.get("data_url", ""))
        )
        return _result(ok, message)

    async def del_qr(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        ok, message = await provider.del_qr(str(body.get("method", "")))
        return _result(ok, message)

    async def set_cookies(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        ok, message = await provider.set_cookies(str(body.get("content", "")))
        return _result(ok, message)

    async def del_cookies(request: web.Request) -> web.StreamResponse:
        ok, message = await provider.del_cookies()
        return _result(ok, message)

    async def set_platforms(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        keys = body.get("platforms")
        if not isinstance(keys, list):
            return _result(False, "platforms must be a list")
        ok, message = await provider.set_platforms(
            str(body.get("key", "")), [str(item) for item in keys]
        )
        return _result(ok, message)

    async def set_bot_settings(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        ok, message = await provider.set_bot_settings(body)
        return _result(ok, message)

    async def set_menu_buttons(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        ok, message = await provider.set_menu_buttons(body)
        return _result(ok, message)

    async def milestone_add(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        invites = _whole(body, "invites")
        days = _whole(body, "days")
        if invites is None or invites < 1:
            return _result(False, "invites must be a whole number")
        if days is None or days < 1:
            return _result(False, "days must be a whole number")
        ok, message = await provider.milestone_add(
            invites, days, str(body.get("plan", ""))
        )
        return _result(ok, message)

    async def milestone_del(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        invites = _whole(body, "invites")
        if invites is None or invites < 1:
            return _result(False, "invites must be a whole number")
        ok, message = await provider.milestone_del(invites)
        return _result(ok, message)

    async def texts(request: web.Request) -> web.StreamResponse:
        return web.json_response({"ok": True, "data": provider.texts()})

    async def save_text(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        key = str(body.get("key", "")).strip()
        if not key:
            return _result(False, "key is required")
        ok, message = await provider.save_text(
            key, str(body.get("my", "")), str(body.get("en", ""))
        )
        return _result(ok, message)

    async def reset_text(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        key = str(body.get("key", "")).strip()
        if not key:
            return _result(False, "key is required")
        ok, message = await provider.reset_text(key, str(body.get("lang", "")))
        return _result(ok, message)

    async def feedback_reply(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        feedback_id = str(body.get("id", "")).strip()
        if not feedback_id:
            return _result(False, "id is required")
        text = str(body.get("text", ""))
        if not text.strip():
            return _result(False, "Reply text is required")
        ok, message = await provider.feedback_reply(feedback_id, text)
        return _result(ok, message)

    async def feedback_delete(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        feedback_id = str(body.get("id", "")).strip()
        if not feedback_id:
            return _result(False, "id is required")
        ok, message = await provider.feedback_delete(feedback_id)
        return _result(ok, message)

    async def template_add(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        name = str(body.get("name", "")).strip()
        if not name:
            return _result(False, "Template name is required")
        text = str(body.get("text", ""))
        if not text.strip():
            return _result(False, "Template text is required")
        ok, message = await provider.template_add(name, text)
        return _result(ok, message)

    async def template_del(request: web.Request) -> web.StreamResponse:
        body = await _read_json(request)
        if body is None:
            return _result(False, "JSON body expected")
        template_id = str(body.get("id", "")).strip()
        if not template_id:
            return _result(False, "id is required")
        ok, message = await provider.template_del(template_id)
        return _result(ok, message)

    app.router.add_get("/", index)
    app.router.add_get("/api/state", state)
    app.router.add_get("/api/logs", logs)
    app.router.add_get("/api/jobs", jobs)
    app.router.add_post("/api/railway/refresh", railway_refresh)
    app.router.add_post("/api/announce", announce)
    app.router.add_post("/api/schedule", schedule)
    app.router.add_post("/api/schedule/cancel", cancel_schedule)
    app.router.add_get("/api/payments.csv", payments_csv)
    app.router.add_get("/api/slip", payment_slip)
    app.router.add_post("/api/plan", set_plan)
    app.router.add_post("/api/plan/add", plan_add)
    app.router.add_post("/api/plan/del", plan_del)
    app.router.add_post("/api/free", set_free_limit)
    app.router.add_post("/api/promos/add", promo_add)
    app.router.add_post("/api/promos/edit", promo_edit)
    app.router.add_post("/api/promos/del", promo_del)
    app.router.add_post("/api/gifts/add", gift_add)
    app.router.add_post("/api/gifts/edit", gift_edit)
    app.router.add_post("/api/gifts/del", gift_del)
    app.router.add_post("/api/payments/decide", decide_payment)
    app.router.add_post("/api/user/lookup", user_lookup)
    app.router.add_post("/api/user/grant", grant_sub)
    app.router.add_post("/api/user/extend_sub", extend_sub)
    app.router.add_post("/api/user/remove_sub", remove_sub)
    app.router.add_post("/api/user/ban", ban_user)
    app.router.add_post("/api/user/unban", unban_user)
    app.router.add_post("/api/user/settings", user_settings)
    app.router.add_post("/api/user/quota", user_quota)
    app.router.add_post("/api/user/reset_usage", user_reset_usage)
    app.router.add_post("/api/user/reset_trial", user_reset_trial)
    app.router.add_post("/api/user/clear", user_clear)
    app.router.add_post("/api/payment-account", set_payment)
    app.router.add_post("/api/qr", set_qr)
    app.router.add_post("/api/qr/delete", del_qr)
    app.router.add_post("/api/cookies", set_cookies)
    app.router.add_post("/api/cookies/delete", del_cookies)
    app.router.add_post("/api/platforms", set_platforms)
    app.router.add_post("/api/bot-settings", set_bot_settings)
    app.router.add_post("/api/menu-buttons", set_menu_buttons)
    app.router.add_post("/api/milestones/add", milestone_add)
    app.router.add_post("/api/milestones/del", milestone_del)
    app.router.add_get("/api/texts", texts)
    app.router.add_post("/api/texts/save", save_text)
    app.router.add_post("/api/texts/reset", reset_text)
    app.router.add_post("/api/feedback/reply", feedback_reply)
    app.router.add_post("/api/feedback/delete", feedback_delete)
    app.router.add_post("/api/templates/add", template_add)
    app.router.add_post("/api/templates/del", template_del)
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
