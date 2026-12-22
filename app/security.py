import hashlib
import json
import secrets
import time
from collections import defaultdict, deque

import win32crypt
from argon2 import PasswordHasher, Type
from argon2.exceptions import VerificationError
from fastapi import Depends, HTTPException, Request

from .db import Login, Session, User, now

hasher = PasswordHasher(type=Type.ID)
dummy = hasher.hash(secrets.token_urlsafe(32))
attempts = defaultdict(deque)


def check_limit(ip):
    q = attempts[ip]
    while q and q[0] < time.monotonic() - 300:
        q.popleft()
    if len(q) >= 6:
        raise HTTPException(429, "rate")
    q.append(time.monotonic())


def verify(user, password):
    try:
        return (
            hasher.verify(user.password if user else dummy, password)
            and user
            and user.enabled
        )
    except VerificationError:
        return False


def seal(identity, user, password):
    data = json.dumps([user, password]).encode()
    return win32crypt.CryptProtectData(data, "MEUC", identity.encode(), None, None, 1)


def unseal(identity, secret):
    try:
        return json.loads(
            win32crypt.CryptUnprotectData(secret, identity.encode(), None, None, 1)[1]
        )
    except Exception:
        raise HTTPException(409, "vault") from None


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def database():
    with Session() as db:
        yield db


def signed(request: Request, db=Depends(database)):
    row = db.get(Login, digest(request.cookies.get("meuc", "")))
    if not row or row.expires <= now():
        raise HTTPException(401, "expired")
    user = db.get(User, row.user_id)
    if not user.enabled:
        raise HTTPException(401, "expired")
    if request.method != "GET" and not secrets.compare_digest(
        row.csrf, request.headers.get("X-CSRF", "")
    ):
        raise HTTPException(403, "csrf")
    request.state.login = row
    return user


def admin(user=Depends(signed)):
    if user.role != "ADMIN":
        raise HTTPException(403, "denied")
    return user
