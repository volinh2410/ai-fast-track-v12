"""Dang nhap JWT. Scope project nam trong token, khong nam o header client."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from typing import Any

from fastapi import HTTPException

from config import JWT_SECRET, JWT_TTL_SECONDS, users
from schemas import Principal


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(text: str) -> bytes:
    pad = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + pad)


def hash_password(password: str, salt: str = "w7-training") -> str:
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return digest.hex()


def verify_password(password: str, expected: str) -> bool:
    return hmac.compare_digest(hash_password(password), hash_password(expected))


def issue_token(username: str) -> str:
    user = users()[username]
    now = int(time.time())
    payload = {
        "sub": username,
        "role": user["role"],
        "projects": list(user["projects"]),
        "iat": now,
        "exp": now + JWT_TTL_SECONDS,
    }
    header = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    body = _b64url(json.dumps(payload, separators=(",", ":")).encode())
    sig = hmac.new(JWT_SECRET.encode("utf-8"), f"{header}.{body}".encode("ascii"), hashlib.sha256).digest()
    return f"{header}.{body}.{_b64url(sig)}"


def decode_token(token: str) -> dict[str, Any]:
    try:
        header, body, sig = token.split(".")
    except ValueError as exc:
        raise HTTPException(status_code=401, detail="invalid bearer token") from exc
    expected = hmac.new(
        JWT_SECRET.encode("utf-8"),
        f"{header}.{body}".encode("ascii"),
        hashlib.sha256,
    ).digest()
    try:
        got = _b64url_decode(sig)
    except Exception as exc:
        raise HTTPException(status_code=401, detail="invalid bearer token") from exc
    if not hmac.compare_digest(expected, got):
        raise HTTPException(status_code=401, detail="invalid bearer token")
    try:
        payload = json.loads(_b64url_decode(body))
    except Exception as exc:
        raise HTTPException(status_code=401, detail="invalid bearer token") from exc
    if int(payload.get("exp") or 0) < int(time.time()):
        raise HTTPException(status_code=401, detail="token expired")
    if payload.get("sub") not in users():
        raise HTTPException(status_code=401, detail="invalid bearer token")
    return payload


def authenticate(username: str, password: str) -> Principal:
    user = users().get(username)
    if user is None or not verify_password(password, user["password"]):
        raise HTTPException(status_code=401, detail="invalid username or password")
    return Principal(username=username, role=user["role"], projects=list(user["projects"]))


def principal_from_header(authorization: str | None) -> Principal:
    if not authorization or not authorization.strip():
        raise HTTPException(status_code=401, detail="missing bearer token")
    scheme, _, token = authorization.strip().partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(status_code=401, detail="invalid bearer token")
    payload = decode_token(token.strip())
    user = users()[payload["sub"]]
    return Principal(
        username=payload["sub"],
        role=user["role"],
        projects=list(user["projects"]),
    )


def resolve_project(principal: Principal, requested: str | None) -> str:
    allowed = [p.upper() for p in principal.projects]
    if requested:
        project = requested.strip().upper()
        if project not in allowed:
            raise HTTPException(status_code=403, detail="project not in token scope")
        return project
    if len(allowed) == 1:
        return allowed[0]
    raise HTTPException(status_code=422, detail="project_id required for multi-project token")
