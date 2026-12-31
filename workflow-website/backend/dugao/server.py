from __future__ import annotations

import json
import re
import threading
import time
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .config import Settings, load_settings
from .db import Database, dumps, loads, new_id, now
from .jobs import JobWorker, create_job, create_artifact
from .security import (
    create_session,
    ensure_admin,
    password_strength_ok,
    revoke_session,
    session_user,
    verify_password,
)


STAGES = {
    "01_analysis",
    "02_concept",
    "03_lead",
    "04_architecture",
    "05_front",
    "06_back",
    "full_book",
}


class ApiError(RuntimeError):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


class WorkbenchServer:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.settings.data_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.db = Database(self.settings.data_dir / "dugao.sqlite3")
        ensure_admin(self.db, settings.admin_username, settings.admin_password)
        self.worker = JobWorker(self.db, settings)
        self.worker.start()

    def close(self) -> None:
        self.worker.stop()
        self.db.close()


def build_handler(app: WorkbenchServer):
    settings = app.settings
    db = app.db

    class Handler(BaseHTTPRequestHandler):
        server_version = "DugaoWorkbench/0.1"
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt: str, *args) -> None:
            # 不记录 URL 查询串、请求体、Cookie 或模型内容。
            return

        @property
        def client_ip(self) -> str:
            return self.client_address[0] if self.client_address else ""

        def send_json(self, data, status: int = 200, headers: dict | None = None) -> None:
            body = dumps(data).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
                "script-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; "
                "frame-ancestors 'none'; form-action 'self'",
            )
            for key, value in (headers or {}).items():
                if isinstance(value, list):
                    for item in value:
                        self.send_header(key, item)
                else:
                    self.send_header(key, value)
            self.end_headers()
            self.wfile.write(body)

        def send_html(self, html: str, status: int = 200) -> None:
            body = html.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def send_text(self, text: str, filename: str) -> None:
            body = text.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def send_static(self, path: Path, content_type: str) -> None:
            try:
                data = path.read_bytes()
            except OSError:
                self.send_json({"error": "资源不存在"}, 404)
                return
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(data)

        def cookies(self) -> dict[str, str]:
            raw = self.headers.get("Cookie")
            if not raw:
                return {}
            jar = SimpleCookie()
            try:
                jar.load(raw)
            except Exception:
                return {}
            return {key: morsel.value for key, morsel in jar.items()}

        def current_user(self):
            token = self.cookies().get("dugao_session")
            found = session_user(db, token)
            if not found:
                return None, None, token
            user, session = found
            return user, session, token

        def require_user(self):
            user, session, token = self.current_user()
            if not user:
                raise ApiError(401, "请先登录")
            if self.command in {"POST", "PUT", "PATCH", "DELETE"}:
                csrf_header = self.headers.get("X-CSRF-Token", "")
                origin = self.headers.get("Origin", "")
                host = self.headers.get("Host", "")
                if not csrf_header or csrf_header != session["csrf"]:
                    raise ApiError(403, "页面安全令牌已失效，请刷新后重试")
                if origin and host and urlparse(origin).netloc != host:
                    raise ApiError(403, "请求来源不一致")
            return user, session, token

        def require_admin(self):
            user, session, token = self.require_user()
            if user["role"] != "admin":
                raise ApiError(403, "仅管理员可访问")
            return user, session, token

        def read_body(self) -> dict:
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0:
                return {}
            if length > settings.max_upload_bytes:
                raise ApiError(413, "提交内容过大")
            raw = self.rfile.read(length)
            try:
                data = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                raise ApiError(400, "请求格式错误") from None
            if not isinstance(data, dict):
                raise ApiError(400, "请求格式错误")
            return data

        def load_project(self, project_id: str, user: dict) -> dict:
            row = db.one(
                "SELECT * FROM projects WHERE id=? AND owner_id=? AND archived=0",
                (project_id, user["id"]),
            )
            if not row:
                raise ApiError(404, "作品不存在或无权访问")
            return dict(row)

        def do_GET(self):
            try:
                parsed = urlparse(self.path)
                path = parsed.path
                query = parse_qs(parsed.query)
                if path == "/healthz":
                    return self.send_json({"ok": True})
                if path.startswith("/api/"):
                    return self.api_get(path, query)
                return self.page_get(path)
            except ApiError as exc:
                return self.send_json({"error": str(exc)}, exc.status)
            except Exception:
                return self.send_json({"error": "服务器内部错误"}, 500)

        def do_POST(self):
            try:
                path = urlparse(self.path).path
                if not path.startswith("/api/"):
                    raise ApiError(404, "不存在的接口")
                return self.api_post(path)
            except ApiError as exc:
                return self.send_json({"error": str(exc)}, exc.status)
            except Exception:
                return self.send_json({"error": "服务器内部错误"}, 500)

        def do_PUT(self):
            try:
                path = urlparse(self.path).path
                if not path.startswith("/api/"):
                    raise ApiError(404, "不存在的接口")
                return self.api_put(path)
            except ApiError as exc:
                return self.send_json({"error": str(exc)}, exc.status)
            except Exception:
                return self.send_json({"error": "服务器内部错误"}, 500)

        def do_DELETE(self):
            try:
                raise ApiError(405, "不支持删除")
            except ApiError as exc:
                return self.send_json({"error": str(exc)}, exc.status)

        def page_get(self, path: str):
            web = settings.web_dir
            if path in {"/login", "/login.html"}:
                return self.send_static(web / "login.html", "text/html; charset=utf-8")
            if path == "/bridge.js":
                return self.send_static(web / "bridge.js", "text/javascript; charset=utf-8")
            if path == "/admin":
                user, _, _ = self.current_user()
                if not user or user["role"] != "admin":
                    return self.redirect("/login?next=/admin")
                return self.send_static(web / "admin.html", "text/html; charset=utf-8")
            if path == "/" or path == "/projects":
                user, _, _ = self.current_user()
                if not user:
                    return self.redirect("/login")
                return self.send_static(web / "projects.html", "text/html; charset=utf-8")
            match = re.fullmatch(r"/workbench/([A-Za-z0-9_.-]+)", path)
            if match:
                user, session, _ = self.current_user()
                if not user:
                    return self.redirect("/login")
                project = self.load_project(match.group(1), user)
                draft = db.one(
                    "SELECT state_json, rev FROM ui_drafts WHERE project_id=?",
                    (project["id"],),
                )
                state = loads(draft["state_json"]) if draft else None
                bootstrap = {
                    "me": {"id": user["id"], "username": user["username"], "role": user["role"]},
                    "project": {"id": project["id"], "title": project["title"], "entry": project["entry"]},
                    "rev": draft["rev"] if draft else 0,
                    "state": state.get("p") if isinstance(state, dict) and "p" in state else state,
                    "books": state.get("books", []) if isinstance(state, dict) else [],
                    "jobs": state.get("jobs", []) if isinstance(state, dict) else [],
                    "csrf": session["csrf"] if session else "",
                }
                html = (web / "workbench.html").read_text(encoding="utf-8")
                inject = (
                    '<script id="dugao-bootstrap" type="application/json">'
                    + dumps(bootstrap).replace("<", "\\u003c")
                    + "</script>"
                    + """<script>
(function(){
  var b=JSON.parse(document.getElementById('dugao-bootstrap').textContent);
  window.__DUGAO__=b;
  var store={};
  if(b.state){
    var root={list:[{state:b.state,jobs:b.jobs||[]}],selected:0,books:b.books||[]};
    store['dugao-supernova-v2']=JSON.stringify(root);
  }
  Object.defineProperty(window,'localStorage',{configurable:true,value:{
    getItem:function(k){return Object.prototype.hasOwnProperty.call(store,k)?store[k]:null},
    setItem:function(k,v){store[k]=String(v)},
    removeItem:function(k){delete store[k]},
    clear:function(){store={}}
  }});
})();
</script><script src="/bridge.js" defer></script>"""
                )
                html = html.replace("</head>", inject + "</head>", 1)
                return self.send_html(html)
            raise ApiError(404, "页面不存在")

        def redirect(self, location: str):
            self.send_response(302)
            self.send_header("Location", location)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def api_get(self, path: str, query: dict):
            if path == "/api/auth/me":
                user, session, _ = self.current_user()
                if not user:
                    return self.send_json({"user": None}, 200)
                return self.send_json({"user": user, "csrf": session["csrf"]})

            user, _, _ = self.require_user()
            if path == "/api/projects":
                rows = db.query(
                    """SELECT id,title,entry,current_stage,created_at,updated_at
                       FROM projects WHERE owner_id=? AND archived=0 ORDER BY updated_at DESC""",
                    (user["id"],),
                )
                return self.send_json({"projects": [dict(r) for r in rows]})

            m = re.fullmatch(r"/api/projects/([^/]+)", path)
            if m:
                project = self.load_project(m.group(1), user)
                return self.send_json({"project": project})

            m = re.fullmatch(r"/api/projects/([^/]+)/workbench", path)
            if m:
                project = self.load_project(m.group(1), user)
                draft = db.one("SELECT state_json,rev,updated_at FROM ui_drafts WHERE project_id=?", (project["id"],))
                versions = db.query(
                    "SELECT id,version,label,created_at FROM ui_versions WHERE project_id=? ORDER BY version DESC LIMIT 50",
                    (project["id"],),
                )
                jobs = db.query(
                    """SELECT id,stage,job_type,status,error,progress_json,created_at,started_at,finished_at,simulated
                       FROM jobs WHERE project_id=? ORDER BY created_at DESC LIMIT 100""",
                    (project["id"],),
                )
                return self.send_json({
                    "project": project,
                    "rev": draft["rev"] if draft else 0,
                    "state": loads(draft["state_json"]) if draft else None,
                    "versions": [dict(r) for r in versions],
                    "jobs": [{**dict(r), "progress": loads(r["progress_json"])} for r in jobs],
                })

            m = re.fullmatch(r"/api/projects/([^/]+)/artifacts", path)
            if m:
                project = self.load_project(m.group(1), user)
                stage = query.get("stage", [""])[0]
                if stage:
                    rows = db.query(
                        """SELECT id,stage,kind,title,text,content_json,version,parent_id,status,
                                  input_refs_json,created_at,confirmed_at
                           FROM artifacts WHERE project_id=? AND stage=? ORDER BY version DESC""",
                        (project["id"], stage),
                    )
                else:
                    rows = db.query(
                        """SELECT id,stage,kind,title,text,content_json,version,parent_id,status,
                                  input_refs_json,created_at,confirmed_at
                           FROM artifacts WHERE project_id=? ORDER BY stage,version DESC""",
                        (project["id"],),
                    )
                return self.send_json({"artifacts": [self.artifact_row(r) for r in rows]})

            m = re.fullmatch(r"/api/projects/([^/]+)/export", path)
            if m:
                project = self.load_project(m.group(1), user)
                draft = db.one("SELECT state_json FROM ui_drafts WHERE project_id=?", (project["id"],))
                envelope = loads(draft["state_json"]) if draft else {}
                state = envelope.get("p") if isinstance(envelope, dict) and isinstance(envelope.get("p"), dict) else envelope
                text = state.get("total") or self.combine_state(state)
                if not text.strip():
                    raise ApiError(409, "还没有可导出的全稿")
                filename = f"dugao-{project['id']}.txt"
                return self.send_text(text, filename)

            m = re.fullmatch(r"/api/jobs/([^/]+)", path)
            if m:
                row = db.one(
                    """SELECT id,project_id,stage,job_type,status,progress_json,result_json,error,
                              model,prompt_version,simulated,created_at,started_at,finished_at
                       FROM jobs WHERE id=? AND owner_id=?""",
                    (m.group(1), user["id"]),
                )
                if not row:
                    raise ApiError(404, "任务不存在")
                data = dict(row)
                data["progress"] = loads(data.pop("progress_json"))
                data["result"] = loads(data.pop("result_json"))
                return self.send_json({"job": data})

            if path == "/api/admin/node-configs":
                admin, _, _ = self.require_admin()
                rows = db.query("SELECT * FROM node_configs ORDER BY stage")
                return self.send_json({"configs": [dict(r) for r in rows]})

            raise ApiError(404, "接口不存在")

        def api_post(self, path: str):
            body = self.read_body()
            if path == "/api/auth/login":
                return self.login(body)
            if path == "/api/auth/logout":
                _, _, token = self.current_user()
                revoke_session(db, token)
                headers = {
                    "Set-Cookie": [
                        "dugao_session=; HttpOnly; SameSite=Lax; Path=/; Max-Age=0",
                        "dugao_csrf=; SameSite=Lax; Path=/; Max-Age=0",
                    ],
                }
                return self.send_json({"ok": True}, headers=headers)

            user, session, _ = self.require_user()

            if path == "/api/projects":
                title = str(body.get("title") or "未命名短篇").strip()[:80]
                entry = str(body.get("entry") or "single")
                if entry not in {"single", "multi", "idea"}:
                    entry = "single"
                project_id = new_id("prj_")
                timestamp = now()
                db.run(
                    """INSERT INTO projects(id,owner_id,title,entry,created_at,updated_at)
                       VALUES(?,?,?,?,?,?)""",
                    project_id, user["id"], title, entry, timestamp, timestamp,
                )
                db.run(
                    "INSERT INTO ui_drafts(project_id,state_json,rev,updated_at) VALUES(?,?,0,?)",
                    project_id, "{}", timestamp,
                )
                return self.send_json({"id": project_id, "title": title}, 201)

            m = re.fullmatch(r"/api/projects/([^/]+)/workbench", path)
            if m:
                return self.save_workbench(m.group(1), user, body)

            m = re.fullmatch(r"/api/projects/([^/]+)/checkpoints", path)
            if m:
                project = self.load_project(m.group(1), user)
                state = body.get("state")
                if not isinstance(state, dict):
                    raise ApiError(400, "缺少作品状态")
                draft = db.one("SELECT rev FROM ui_drafts WHERE project_id=?", (project["id"],))
                current_rev = int(draft["rev"]) if draft else 1
                rev = int(body.get("rev") or current_rev)
                self.upsert_state(project["id"], state, rev)
                version_row = db.one(
                    "SELECT COALESCE(MAX(version),0)+1 AS v FROM ui_versions WHERE project_id=?",
                    (project["id"],),
                )
                version = int(version_row["v"])
                vid = new_id("ver_")
                db.run(
                    """INSERT INTO ui_versions(id,project_id,version,label,state_json,created_by,created_at)
                       VALUES(?,?,?,?,?,?,?)""",
                    vid, project["id"], version, str(body.get("label") or "手动快照")[:120],
                    dumps(state), user["id"], now(),
                )
                return self.send_json({"id": vid, "version": version, "rev": rev + 1}, 201)

            m = re.fullmatch(r"/api/projects/([^/]+)/artifacts", path)
            if m:
                project = self.load_project(m.group(1), user)
                stage = str(body.get("stage") or "")
                if stage not in STAGES:
                    raise ApiError(400, "未知创作阶段")
                text = str(body.get("text") or "")
                content = body.get("content") if isinstance(body.get("content"), dict) else {}
                artifact_id = create_artifact(
                    db,
                    project_id=project["id"],
                    stage=stage,
                    title=str(body.get("title") or stage)[:160],
                    text=text,
                    content=content,
                    status="confirmed" if body.get("confirm") else "draft",
                    input_refs=body.get("refs") if isinstance(body.get("refs"), dict) else {},
                    created_by=user["id"],
                    confirm=bool(body.get("confirm")),
                )
                return self.send_json({"id": artifact_id}, 201)

            m = re.fullmatch(r"/api/projects/([^/]+)/jobs", path)
            if m:
                project = self.load_project(m.group(1), user)
                job_type = str(body.get("job_type") or "")
                stage = str(body.get("stage") or "")
                if job_type not in {"skill_analysis", "node_generation"}:
                    raise ApiError(400, "不支持的任务类型")
                if stage not in STAGES:
                    raise ApiError(400, "未知创作阶段")
                input_data = body.get("input") if isinstance(body.get("input"), dict) else {}
                idem = body.get("idempotency_key")
                if idem:
                    existing = db.one(
                        "SELECT id,status FROM jobs WHERE project_id=? AND idempotency_key=?",
                        (project["id"], str(idem)[:120]),
                    )
                    if existing:
                        return self.send_json({"id": existing["id"], "status": existing["status"], "duplicate": True})
                job_id = create_job(
                    db,
                    project_id=project["id"],
                    owner_id=user["id"],
                    stage=stage,
                    job_type=job_type,
                    input_data=input_data,
                    model=str(body.get("model") or "")[:160],
                    idempotency_key=str(idem)[:120] if idem else None,
                )
                return self.send_json({"id": job_id, "status": "queued"}, 202)

            m = re.fullmatch(r"/api/artifacts/([^/]+)/confirm", path)
            if m:
                artifact = db.one(
                    """SELECT a.* FROM artifacts a JOIN projects p ON p.id=a.project_id
                       WHERE a.id=? AND p.owner_id=?""",
                    (m.group(1), user["id"]),
                )
                if not artifact:
                    raise ApiError(404, "稿件版本不存在")
                db.run(
                    "UPDATE artifacts SET status='confirmed',confirmed_at=? WHERE id=?",
                    (now(), artifact["id"]),
                )
                return self.send_json({"ok": True})

            if path == "/api/account/password":
                old_password = str(body.get("old_password") or "")
                new_password = str(body.get("new_password") or "")
                row = db.one("SELECT password_hash FROM users WHERE id=?", (user["id"],))
                if not verify_password(old_password, row["password_hash"]):
                    raise ApiError(403, "原密码不正确")
                if not password_strength_ok(new_password):
                    raise ApiError(400, "新密码至少 10 位，且不超过 200 位")
                from .security import hash_password
                db.run("UPDATE users SET password_hash=? WHERE id=?", (hash_password(new_password), user["id"]))
                db.run("UPDATE sessions SET revoked=1 WHERE user_id=? AND token_hash<>?", (user["id"], ""))
                return self.send_json({"ok": True})

            if path == "/api/admin/node-configs":
                admin, _, _ = self.require_admin()
                stage = str(body.get("stage") or "")
                if stage not in STAGES:
                    raise ApiError(400, "未知节点")
                params = body.get("params") if isinstance(body.get("params"), dict) else {}
                existing = db.one("SELECT prompt_version FROM node_configs WHERE stage=?", (stage,))
                version = int(existing["prompt_version"] if existing else 0) + 1
                db.run(
                    """INSERT INTO node_configs(stage,enabled,model,system_prompt,user_template,
                       params_json,prompt_version,updated_at,updated_by)
                       VALUES(?,?,?,?,?,?,?,?,?)
                       ON CONFLICT(stage) DO UPDATE SET
                         enabled=excluded.enabled,model=excluded.model,
                         system_prompt=excluded.system_prompt,user_template=excluded.user_template,
                         params_json=excluded.params_json,prompt_version=excluded.prompt_version,
                         updated_at=excluded.updated_at,updated_by=excluded.updated_by""",
                    stage,
                    1 if body.get("enabled") else 0,
                    str(body.get("model") or "")[:160],
                    str(body.get("system_prompt") or ""),
                    str(body.get("user_template") or ""),
                    dumps(params),
                    version,
                    now(),
                    admin["id"],
                )
                db.run(
                    "INSERT INTO audit_logs(user_id,action,created_at,detail_json) VALUES(?,?,?,?)",
                    admin["id"], "admin.node_config.update", now(), dumps({"stage": stage, "version": version}),
                )
                return self.send_json({"ok": True, "prompt_version": version})

            raise ApiError(404, "接口不存在")

        def api_put(self, path: str):
            user, _, _ = self.require_user()
            m = re.fullmatch(r"/api/projects/([^/]+)/workbench", path)
            if m:
                body = self.read_body()
                return self.save_workbench(m.group(1), user, body)
            raise ApiError(404, "接口不存在")

        def login(self, body: dict):
            username = str(body.get("username") or "").strip()
            password = str(body.get("password") or "")
            if not username or not password:
                raise ApiError(400, "请输入账号和密码")
            row = db.one("SELECT * FROM users WHERE username=?", (username,))
            # 固定做一次哈希校验，降低用户名枚举的时间差异。
            valid = verify_password(password, row["password_hash"]) if row else False
            if not row or not valid:
                time.sleep(0.4)
                raise ApiError(401, "账号或密码错误")
            token, csrf, expires = create_session(
                db, row["id"], settings.session_hours, self.client_ip, self.headers.get("User-Agent", "")
            )
            cookie_secure = "; Secure" if settings.cookie_secure else ""
            max_age = settings.session_hours * 3600
            headers = {
                "Set-Cookie": [
                    (
                        f"dugao_session={token}; HttpOnly; SameSite=Lax; Path=/; "
                        f"Max-Age={max_age}{cookie_secure}"
                    ),
                    (
                        f"dugao_csrf={csrf}; SameSite=Lax; Path=/; Max-Age={max_age}{cookie_secure}"
                    ),
                ]
            }
            return self.send_json(
                {"user": {"id": row["id"], "username": row["username"], "role": row["role"]}, "csrf": csrf},
                headers=headers,
            )

        def upsert_state(self, project_id: str, state: dict, rev: int) -> None:
            timestamp = now()
            existing = db.one("SELECT rev FROM ui_drafts WHERE project_id=?", (project_id,))
            if not existing:
                db.run(
                    "INSERT INTO ui_drafts(project_id,state_json,rev,updated_at) VALUES(?,?,?,?)",
                    project_id, dumps(state), rev, timestamp,
                )
            else:
                if int(existing["rev"]) != rev:
                    raise ApiError(409, "服务器已有更新版本，请刷新页面后复制当前内容再覆盖")
                db.run(
                    "UPDATE ui_drafts SET state_json=?,rev=rev+1,updated_at=? WHERE project_id=?",
                    dumps(state), timestamp, project_id,
                )
            db.run("UPDATE projects SET updated_at=? WHERE id=?", (timestamp, project_id))

        def save_workbench(self, project_id: str, user: dict, body: dict):
            project = self.load_project(project_id, user)
            state = body.get("state")
            if not isinstance(state, dict):
                raise ApiError(400, "缺少工作台状态")
            rev = int(body.get("rev") or 0)
            self.upsert_state(project["id"], state, rev)
            new_rev = rev + 1
            # 关键阶段字段同步为可查询稿件；自动保存只更新当前草稿，不制造大量版本。
            page_state = state.get("p") if isinstance(state.get("p"), dict) else state
            self.sync_stage_drafts(project["id"], page_state, user["id"])
            return self.send_json({"ok": True, "rev": new_rev, "updated_at": now()})

        def sync_stage_drafts(self, project_id: str, state: dict, user_id: str) -> None:
            mapping = [
                ("03_lead", "lead", "定稿导语"),
                ("04_architecture", "planText", "卡点前架构"),
                ("05_front", "frontText", "卡点前正文"),
                ("06_back", "backText", "卡点后正文"),
                ("full_book", "total", "全稿"),
            ]
            refs = {"source": "v6-ui-autosave"}
            for stage, field, title in mapping:
                text = str(state.get(field) or "")
                if not text.strip():
                    continue
                row = db.one(
                    """SELECT id FROM artifacts
                       WHERE project_id=? AND stage=? AND status='draft'
                       ORDER BY version DESC LIMIT 1""",
                    (project_id, stage),
                )
                if row:
                    db.run(
                        """UPDATE artifacts SET text=?,content_json=?,checksum=?,created_at=?
                           WHERE id=?""",
                        text,
                        dumps({"ui_field": field}),
                        str(len(text)),
                        now(),
                        row["id"],
                    )
                else:
                    create_artifact(
                        db,
                        project_id=project_id,
                        stage=stage,
                        title=title,
                        text=text,
                        content={"ui_field": field},
                        created_by=user_id,
                        input_refs=refs,
                    )

        def artifact_row(self, row) -> dict:
            data = dict(row)
            data["content"] = loads(data.pop("content_json"))
            data["input_refs"] = loads(data.pop("input_refs_json"))
            return data

        def combine_state(self, state: dict) -> str:
            lead = str(state.get("lead") or "").strip()
            front = str(state.get("frontText") or "").strip()
            back = str(state.get("backText") or "").strip()
            parts = [x for x in [lead, front, back] if x]
            return "\n\n".join(parts)

    return Handler


def serve(settings: Settings | None = None) -> tuple[ThreadingHTTPServer, WorkbenchServer]:
    settings = settings or load_settings()
    app = WorkbenchServer(settings)
    handler = build_handler(app)
    httpd = ThreadingHTTPServer((settings.host, settings.port), handler)
    return httpd, app


def main() -> None:
    settings = load_settings()
    httpd, app = serve(settings)
    print(f"[渡稿] 服务已启动：http://{settings.host}:{settings.port}")
    print("[渡稿] 仅监听本机；公网部署请使用 HTTPS 反向代理。")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        app.close()


if __name__ == "__main__":
    main()
