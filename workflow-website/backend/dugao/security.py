from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from datetime import datetime, timezone

from .db import Database, new_id, now


PBKDF2_ITERATIONS = 240_000


def hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt), PBKDF2_ITERATIONS
    ).hex()
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${digest}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, iterations, salt, expected = encoded.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            bytes.fromhex(salt),
            int(iterations),
        ).hex()
        return hmac.compare_digest(digest, expected)
    except (ValueError, TypeError):
        return False


def create_user(db: Database, username: str, password: str, role: str = "author") -> str:
    user_id = new_id("u_")
    db.run(
        "INSERT INTO users(id, username, password_hash, role, created_at) VALUES(?,?,?,?,?)",
        user_id,
        username.strip(),
        hash_password(password),
        role,
        now(),
    )
    return user_id


def ensure_admin(db: Database, username: str, password: str | None) -> None:
    row = db.one("SELECT id FROM users WHERE username=?", (username,))
    if row:
        if password:
            db.run(
                "UPDATE users SET password_hash=?, role='admin' WHERE id=?",
                hash_password(password),
                row["id"],
            )
        else:
            db.run("UPDATE users SET role='admin' WHERE id=?", row["id"])
        return
    if not password:
        # 首次部署未给密码时生成一次性随机密码，只在启动终端显示一次。
        password = secrets.token_urlsafe(18)
        print(f"[渡稿] 已创建初始管理员 {username}，初始密码：{password}")
        print("[渡稿] 请登录后尽快修改；该密码不会写入数据库明文或日志。")
    create_user(db, username, password, "admin")


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_session(
    db: Database,
    user_id: str,
    hours: int,
    ip: str = "",
    user_agent: str = "",
) -> tuple[str, str, str]:
    token = secrets.token_urlsafe(32)
    csrf = secrets.token_urlsafe(24)
    created = now()
    db.run(
        """INSERT INTO sessions(token_hash,user_id,csrf_token,created_at,expires_at,ip,user_agent)
           VALUES(?,?,?,?,?,?,?)""",
        _token_hash(token),
        user_id,
        csrf,
        created,
        created + hours * 3600,
        ip[:128],
        user_agent[:300],
    )
    return token, csrf, str(created + hours * 3600)


def session_user(db: Database, token: str | None) -> tuple[dict, dict] | None:
    if not token:
        return None
    row = db.one(
        """SELECT s.csrf_token, s.expires_at, s.revoked, u.id AS user_id, u.username, u.role
           FROM sessions s JOIN users u ON u.id=s.user_id
           WHERE s.token_hash=?""",
        _token_hash(token),
    )
    if not row or row["revoked"] or row["expires_at"] < now():
        return None
    user = {"id": row["user_id"], "username": row["username"], "role": row["role"]}
    session = {"csrf": row["csrf_token"], "expires_at": row["expires_at"]}
    return user, session


def revoke_session(db: Database, token: str | None) -> None:
    if token:
        db.run("UPDATE sessions SET revoked=1 WHERE token_hash=?", _token_hash(token))


def password_strength_ok(password: str) -> bool:
    return isinstance(password, str) and 10 <= len(password) <= 200
