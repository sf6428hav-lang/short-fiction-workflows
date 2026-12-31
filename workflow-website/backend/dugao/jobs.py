from __future__ import annotations

import json
import re
import threading
import time
from typing import Any

from .db import Database, dumps, loads, new_id, now
from .llm import ModelCallError, ModelNotConfigured, chat_completion
from .skill_runner import SkillExecutionError, execute_analysis


TERMINAL_STATUSES = {"succeeded", "failed", "cancelled", "interrupted"}
VARIABLE_RE = re.compile(r"\{\{\s*([a-zA-Z0-9_.一-鿿]+)\s*\}\}")


def flatten(data: Any, prefix: str = "", out: dict[str, str] | None = None) -> dict[str, str]:
    if out is None:
        out = {}
    if isinstance(data, dict):
        for key, value in data.items():
            path = f"{prefix}.{key}" if prefix else str(key)
            flatten(value, path, out)
    elif isinstance(data, list):
        out[prefix] = "\n\n".join(str(x) for x in data)
    elif data is None:
        out[prefix] = ""
    else:
        out[prefix] = str(data)
    return out


def render_template(template: str, variables: dict[str, Any]) -> str:
    flat = flatten(variables)

    def replace(match: re.Match) -> str:
        key = match.group(1)
        if key in flat:
            return flat[key]
        if key.startswith("input.") and key[6:] in flat:
            return flat[key[6:]]
        return ""

    return VARIABLE_RE.sub(replace, template or "")


def next_artifact_version(db: Database, project_id: str, stage: str) -> int:
    row = db.one(
        "SELECT COALESCE(MAX(version),0)+1 AS v FROM artifacts WHERE project_id=? AND stage=?",
        (project_id, stage),
    )
    return int(row["v"])


def create_artifact(
    db: Database,
    *,
    project_id: str,
    stage: str,
    title: str,
    text: str,
    content: dict | None = None,
    status: str = "draft",
    source_job_id: str | None = None,
    input_refs: dict | None = None,
    created_by: str = "system",
    parent_id: str | None = None,
    confirm: bool = False,
) -> str:
    artifact_id = new_id("art_")
    version = next_artifact_version(db, project_id, stage)
    timestamp = now()
    checksum = str(len(text))
    db.run(
        """INSERT INTO artifacts(
            id,project_id,stage,kind,title,text,content_json,version,parent_id,
            source_job_id,status,input_refs_json,checksum,created_by,created_at,confirmed_at)
           VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        artifact_id,
        project_id,
        stage,
        "bundle" if content else "text",
        title,
        text,
        dumps(content or {}),
        version,
        parent_id,
        source_job_id,
        "confirmed" if confirm else status,
        dumps(input_refs or {}),
        checksum,
        created_by,
        timestamp,
        timestamp if confirm else None,
    )
    return artifact_id


def create_job(
    db: Database,
    *,
    project_id: str,
    owner_id: str,
    stage: str,
    job_type: str,
    input_data: dict,
    model: str = "",
    idempotency_key: str | None = None,
) -> str:
    job_id = new_id("job_")
    timestamp = now()
    db.run(
        """INSERT INTO jobs(
            id,project_id,owner_id,stage,job_type,status,input_json,created_at,model,idempotency_key)
           VALUES(?,?,?,?,?,'queued',?,?,?,?)""",
        job_id,
        project_id,
        owner_id,
        stage,
        job_type,
        dumps(input_data),
        timestamp,
        model,
        idempotency_key,
    )
    db.run(
        "INSERT INTO audit_logs(user_id,action,project_id,job_id,created_at) VALUES(?,?,?,?,?)",
        owner_id,
        f"job.{job_type}.queued",
        project_id,
        job_id,
        timestamp,
    )
    return job_id


def update_job(db: Database, job_id: str, status: str, **fields: Any) -> None:
    allowed = {
        "progress_json",
        "result_json",
        "error",
        "started_at",
        "finished_at",
        "lease_until",
        "attempt",
        "model",
        "prompt_version",
        "executor",
        "simulated",
        "request_json",
    }
    sets = ["status=?"]
    args: list[Any] = [status]
    for key, value in fields.items():
        if key not in allowed:
            continue
        if key.endswith("_json"):
            value = dumps(value)
        sets.append(f"{key}=?")
        args.append(value)
    args.append(job_id)
    db.run(f"UPDATE jobs SET {', '.join(sets)} WHERE id=?", tuple(args))


class JobWorker(threading.Thread):
    daemon = True

    def __init__(self, db: Database, settings):
        super().__init__(name="dugao-job-worker")
        self.db = db
        self.settings = settings
        self.stop_event = threading.Event()
        self.current_job_id: str | None = None

    def stop(self) -> None:
        self.stop_event.set()

    def run(self) -> None:
        while not self.stop_event.is_set():
            row = self.db.one(
                """SELECT * FROM jobs
                   WHERE status='queued'
                   ORDER BY priority DESC, created_at ASC LIMIT 1"""
            )
            if not row:
                self.stop_event.wait(1.5)
                continue
            self.current_job_id = row["id"]
            try:
                self.execute(dict(row))
            except Exception as exc:  # 后台线程不能退出
                update_job(
                    self.db,
                    row["id"],
                    "failed",
                    error=f"执行器异常：{type(exc).__name__}",
                    finished_at=now(),
                )
            finally:
                self.current_job_id = None

    def execute(self, job: dict) -> None:
        job_id = job["id"]
        input_data = loads(job["input_json"])
        update_job(
            self.db,
            job_id,
            "running",
            started_at=now(),
            lease_until=now() + self.settings.request_timeout + 120,
            attempt=int(job["attempt"]) + 1,
            executor="dugao-worker/0.1",
        )
        try:
            if job["job_type"] == "skill_analysis":
                result = self.run_analysis(job, input_data)
            elif job["job_type"] == "node_generation":
                result = self.run_generation(job, input_data)
            else:
                raise SkillExecutionError(f"未知任务类型：{job['job_type']}")

            artifact_id = None
            if result.get("artifact"):
                artifact = result["artifact"]
                artifact_id = create_artifact(
                    self.db,
                    project_id=job["project_id"],
                    stage=artifact["stage"],
                    title=artifact["title"],
                    text=artifact.get("text", ""),
                    content=artifact.get("content"),
                    source_job_id=job_id,
                    input_refs=input_data.get("refs", {}),
                    created_by=job["owner_id"],
                )
                result["artifact_id"] = artifact_id

            update_job(
                self.db,
                job_id,
                "succeeded",
                result_json=result,
                finished_at=now(),
                lease_until=None,
                simulated=1 if result.get("simulated") else 0,
            )
            self.db.run(
                "UPDATE projects SET updated_at=? WHERE id=?",
                (now(), job["project_id"]),
            )
        except (ModelNotConfigured, ModelCallError, SkillExecutionError) as exc:
            update_job(
                self.db,
                job_id,
                "failed",
                error=str(exc),
                finished_at=now(),
                lease_until=None,
            )
        except Exception:
            update_job(
                self.db,
                job_id,
                "failed",
                error="服务端执行失败，请查看服务器日志；未将该结果标记为成功。",
                finished_at=now(),
                lease_until=None,
            )
            raise

    def run_analysis(self, job: dict, input_data: dict) -> dict:
        if not self.settings.model_enabled:
            raise ModelNotConfigured("模型网关或密钥尚未在服务器配置，不能真实执行拆文 Skill")
        model = (
            input_data.get("model")
            or self.node_model("01_analysis")
            or self.settings.default_model
        )
        if not model:
            raise ModelNotConfigured("请在管理员后台为 01 拆文节点配置模型 ID")

        source = input_data.get("source", "")
        title = input_data.get("title", "未命名作品")
        self.db.run(
            "INSERT INTO sources(id,project_id,kind,title,content,meta_json,created_at) VALUES(?,?,?,?,?,?,?)",
            new_id("src_"),
            job["project_id"],
            "reference",
            title,
            source,
            dumps({"job_id": job["id"]}),
            now(),
        )

        def progress(message: str, payload: dict) -> None:
            update_job(self.db, job["id"], "running", progress_json=payload)

        result = execute_analysis(
            job_id=job["id"],
            title=title,
            source=source,
            data_dir=self.settings.data_dir,
            skill_dir=self.settings.skill_dir,
            model=model,
            base_url=self.settings.openai_base_url,
            api_key=self.settings.api_key or "",
            timeout=self.settings.request_timeout,
            progress=progress,
        )
        files = result["files"]
        return {
            "simulated": False,
            "message": "原版 Skill 已执行并通过验收脚本",
            "metrics": result["metrics"],
            "validation": result["validation"],
            "run_dir": result["run_dir"],
            "usage": result.get("usage", {}),
            "artifact": {
                "stage": "01_analysis",
                "title": f"{title} · 拆文成果",
                "text": files.get("拆文报告.md", ""),
                "content": files,
            },
        }

    def node_model(self, stage: str) -> str:
        row = self.db.one("SELECT model FROM node_configs WHERE stage=?", (stage,))
        return (row["model"] if row else "") or ""

    def run_generation(self, job: dict, input_data: dict) -> dict:
        stage = job["stage"]
        config = self.db.one("SELECT * FROM node_configs WHERE stage=?", (stage,))
        if not config or not config["enabled"]:
            raise ModelNotConfigured("该创作节点尚未由管理员启用和配置提示词")
        system_prompt = config["system_prompt"] or ""
        user_template = config["user_template"] or ""
        if not system_prompt.strip() and not user_template.strip():
            raise ModelNotConfigured("该节点正式提示词为空，已阻止生成；可先在页面手动保存")
        if not self.settings.model_enabled:
            raise ModelNotConfigured("模型网关或密钥尚未在服务器配置")

        variables = input_data.get("variables", {})
        user_content = render_template(user_template, variables)
        if not user_content.strip():
            user_content = json.dumps(variables, ensure_ascii=False, indent=2)
        messages = []
        if system_prompt.strip():
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": user_content})

        params = loads(config["params_json"], {})
        model = config["model"] or self.settings.default_model
        if not model:
            raise ModelNotConfigured("请为该节点配置模型 ID")

        update_job(
            self.db,
            job["id"],
            "running",
            model=model,
            prompt_version=str(config["prompt_version"]),
            request_json={"messages": messages, "model": model, "params": params},
        )
        response = chat_completion(
            base_url=self.settings.openai_base_url,
            api_key=self.settings.api_key or "",
            model=model,
            messages=messages,
            params=params,
            timeout=self.settings.request_timeout,
        )
        text = response["content"].strip()
        if not text:
            raise SkillExecutionError("模型返回为空，未保存为成功稿件")
        return {
            "simulated": False,
            "text": text,
            "usage": response.get("usage", {}),
            "artifact": {
                "stage": stage,
                "title": input_data.get("title", "生成结果"),
                "text": text,
            },
        }


def reset_interrupted_jobs(db: Database) -> None:
    db.run(
        """UPDATE jobs SET status='interrupted', error='服务重启时任务正在请求，结果未知；请核对网关账单后手动重跑。',
           finished_at=?, lease_until=NULL WHERE status='running'""",
        (now(),),
    )
