from __future__ import annotations

import json
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import http.cookiejar
from pathlib import Path

from backend.dugao.config import Settings
from backend.dugao.server import serve


class ServerTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        data = Path(cls.tmp.name) / "data"
        cls.settings = Settings(
            host="127.0.0.1",
            port=0,
            data_dir=data,
            web_dir=Path(__file__).resolve().parents[1] / "web",
            skill_dir=Path(__file__).resolve().parents[1] / "skills" / "story-short-analyze",
            admin_username="admin",
            admin_password="test-password-123",
            session_hours=1,
            cookie_secure=False,
            openai_base_url="",
            default_model="",
            openai_api_key=None,
            key_file=None,
            request_timeout=5,
            max_upload_bytes=1024 * 1024,
            allow_simulated_executor=False,
        )
        cls.httpd, cls.app = serve(cls.settings)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.port}"

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.app.close()
        cls.tmp.cleanup()

    def setUp(self):
        self.cookies = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.cookies)
        )
        self.csrf = ""

    def request(self, method, path, body=None, csrf=True):
        data = None
        headers = {}
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if csrf and method not in {"GET", "HEAD"} and self.csrf:
            headers["X-CSRF-Token"] = self.csrf
        req = urllib.request.Request(self.base + path, data=data, headers=headers, method=method)
        try:
            with self.opener.open(req, timeout=10) as resp:
                raw = resp.read().decode("utf-8")
                if "application/json" in resp.headers.get("Content-Type", ""):
                    return resp.status, json.loads(raw) if raw else {}
                return resp.status, raw
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8")
            return exc.code, json.loads(raw) if raw else {}

    def login(self):
        status, data = self.request(
            "POST",
            "/api/auth/login",
            {"username": "admin", "password": "test-password-123"},
            csrf=False,
        )
        self.assertEqual(status, 200, data)
        self.csrf = data["csrf"]

    def test_auth_project_persistence_artifact_export_and_job_failure(self):
        status, _ = self.request("GET", "/api/projects")
        self.assertEqual(status, 401)

        status, data = self.request(
            "POST",
            "/api/auth/login",
            {"username": "admin", "password": "wrong"},
            csrf=False,
        )
        self.assertEqual(status, 401)

        self.login()

        status, data = self.request("GET", "/api/auth/me")
        self.assertEqual(status, 200)
        self.assertEqual(data["user"]["role"], "admin")

        status, project = self.request(
            "POST", "/api/projects", {"title": "验收样稿", "entry": "single"}
        )
        self.assertEqual(status, 201, project)
        pid = project["id"]

        state = {
            "name": "验收样稿",
            "lead": "她替人顶罪三年，出狱那天却发现母亲早已把家产给了妹妹。",
            "frontText": "第1章\n样例正文",
            "backText": "第5章\n后续正文",
            "total": "导语\n\n第1章\n样例正文\n\n第5章\n后续正文",
        }
        status, saved = self.request(
            "PUT", f"/api/projects/{pid}/workbench", {"rev": 0, "state": {"p": state, "books": [], "jobs": []}}
        )
        self.assertEqual(status, 200, saved)
        self.assertEqual(saved["rev"], 1)

        status, loaded = self.request("GET", f"/api/projects/{pid}/workbench")
        self.assertEqual(status, 200)
        self.assertEqual(loaded["state"]["p"]["lead"], state["lead"])
        self.assertEqual(loaded["rev"], 1)

        status, artifacts = self.request("GET", f"/api/projects/{pid}/artifacts?stage=03_lead")
        self.assertEqual(status, 200)
        self.assertTrue(artifacts["artifacts"])
        lead_id = artifacts["artifacts"][0]["id"]

        status, confirmed = self.request("POST", f"/api/artifacts/{lead_id}/confirm", {})
        self.assertEqual(status, 200, confirmed)

        status, checkpoint = self.request(
            "POST",
            f"/api/projects/{pid}/checkpoints",
            {"rev": 1, "label": "测试版本", "state": {"p": state, "books": [], "jobs": []}},
        )
        self.assertEqual(status, 201, checkpoint)
        self.assertEqual(checkpoint["version"], 1)

        status, export = self.request("GET", f"/api/projects/{pid}/export")
        self.assertEqual(status, 200)

        status, job = self.request(
            "POST",
            f"/api/projects/{pid}/jobs",
            {
                "stage": "01_analysis",
                "job_type": "skill_analysis",
                "input": {"title": "虚构样稿", "source": "这是一段用于任务链路测试的虚构正文。" * 20},
            },
        )
        self.assertEqual(status, 202, job)
        job_id = job["id"]

        final_status = None
        result = {}
        for _ in range(30):
            status, result = self.request("GET", f"/api/jobs/{job_id}")
            self.assertEqual(status, 200)
            final_status = result["job"]["status"]
            if final_status in {"failed", "succeeded", "interrupted"}:
                break
            time.sleep(0.2)
        self.assertEqual(final_status, "failed", result)
        self.assertIn("模型", result["job"]["error"])

        status, configs = self.request("GET", "/api/admin/node-configs")
        self.assertEqual(status, 200)
        self.assertTrue(any(c["stage"] == "01_analysis" for c in configs["configs"]))

    def test_login_page_and_static_bridge(self):
        with self.opener.open(self.base + "/login", timeout=10) as resp:
            self.assertEqual(resp.status, 200)
            self.assertIn("登录渡稿", resp.read().decode("utf-8"))
        with self.opener.open(self.base + "/bridge.js", timeout=10) as resp:
            self.assertEqual(resp.status, 200)
            self.assertIn("dugao-bootstrap", resp.read().decode("utf-8"))

    def test_project_owner_isolation(self):
        self.login()
        _, project = self.request("POST", "/api/projects", {"title": "私有作品"})
        pid = project["id"]

        # 直接在库中插入另一个用户和会话，验证属主过滤。
        from backend.dugao.security import create_user, create_session

        other = create_user(self.app.db, "other", "other-password-123", "author")
        token, csrf, _ = create_session(self.app.db, other, 1)
        req = urllib.request.Request(
            self.base + f"/api/projects/{pid}",
            headers={"Cookie": f"dugao_session={token}", "X-CSRF-Token": csrf},
        )
        try:
            with urllib.request.urlopen(req, timeout=10):
                self.fail("不应允许访问他人作品")
        except urllib.error.HTTPError as exc:
            self.assertEqual(exc.code, 404)


if __name__ == "__main__":
    unittest.main()
