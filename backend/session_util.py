# -*- coding: utf-8 -*-
from __future__ import annotations
from auth import user_of

COOKIE = "malframe_session"
TOKEN_HDR = "X-Malframe-Token"


def _norm_token(value) -> str | None:
    if value is None:
        return None
    if isinstance(value, (list, tuple)):
        value = value[0] if value else None
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _token_from(request) -> str | None:
    try:
        cookies = request.cookies
        if hasattr(cookies, "get"):
            t = _norm_token(cookies.get(COOKIE))
            if t:
                return t
        if isinstance(cookies, dict):
            t = _norm_token(cookies.get(COOKIE))
            if t:
                return t
    except Exception:
        pass
    try:
        headers = request.headers
        if hasattr(headers, "get"):
            return _norm_token(headers.get(TOKEN_HDR) or headers.get(TOKEN_HDR.lower()))
    except Exception:
        pass
    return None


def current_user(request):
    return user_of(_token_from(request))


def require_login(request):
    u = current_user(request)
    if not u:
        raise PermissionError("未登录")
    return u


def require_write(request):
    u = require_login(request)
    if u.get("role") != "dispatcher":
        raise PermissionError("只读账号不可写")
    return u
