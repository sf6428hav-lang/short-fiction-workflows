from __future__ import annotations

import json
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Callable

from .llm import chat_completion


ALLOWED_FILES = {"拆文报告.md", "情节节点.md", "写作手法.md", "_meta.json"}
FILE_BLOCK_RE = re.compile(
    r"<<<FILE:\s*([^>]+?)\s*>>>\s*(.*?)\s*<<<END FILE>>>",
    re.DOTALL,
)


class SkillExecutionError(RuntimeError):
    pass


def safe_name(name: str, default: str = "未命名作品") -> str:
    name = (name or default).strip()
    name = re.sub(r"[\\/:*?\"<>|\x00-\x1f]", "_", name)
    name = name.strip(" .") or default
    return name[:80]


def run_node_script(script: Path, *args: str, timeout: int = 120) -> dict:
    node = shutil.which("node")
    if not node:
        raise SkillExecutionError("服务器未安装 Node.js，无法运行原版拆文度量/验收脚本")
    proc = subprocess.run(
        [node, str(script), *args],
        cwd=str(script.parent.parent),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )
    if proc.returncode != 0:
        raise SkillExecutionError(
            f"原版脚本执行失败（{script.name}，退出码 {proc.returncode}）："
            f"{(proc.stderr or proc.stdout)[-2000:]}"
        )
    stdout = proc.stdout.strip()
    try:
        return json.loads(stdout)
    except json.JSONDecodeError:
        return {"raw": stdout}


def extract_files(content: str, expected: list[str]) -> dict[str, str]:
    found: dict[str, str] = {}
    for match in FILE_BLOCK_RE.finditer(content):
        name = Path(match.group(1).strip()).name
        if name in ALLOWED_FILES and name in expected:
            found[name] = match.group(2).strip() + "\n"
    missing = [name for name in expected if not found.get(name, "").strip()]
    if missing and len(expected) == 1 and expected[0] not in found:
        # 模型未按协议分包时，单文件阶段允许整段返回。
        name = expected[0]
        if name != "_meta.json":
            found[name] = content.strip() + "\n"
            missing = []
    if missing:
        raise SkillExecutionError("Skill 返回缺少文件：" + "、".join(missing))
    return found


def read_skill_file(skill_dir: Path, relative: str) -> str:
    path = (skill_dir / relative).resolve()
    root = skill_dir.resolve()
    if root not in path.parents and path != root:
        raise SkillExecutionError("非法 Skill 文件路径")
    return path.read_text(encoding="utf-8")


def stage_references(skill_dir: Path, stage: int, source: str) -> list[tuple[str, str]]:
    refs = [("SKILL.md", read_skill_file(skill_dir, "SKILL.md"))]
    if stage in {2, 3}:
        names = [
            "references/output-contract.md",
            "references/stage2-3-structure-emotion.md",
            "references/analysis-short-genres.md",
        ]
        if re.search(r"悬疑|证据|谎言|真相|凶手|规则|怪谈", source):
            names.append("references/analysis-short-suspense.md")
        if re.search(r"重生|弹幕|系统|循环|规则|机制|穿越", source):
            names.append("references/analysis-short-mechanics.md")
    else:
        names = [
            "references/output-contract.md",
            "references/stage4-6-reversal-summary.md",
            "references/analysis-characters.md",
        ]
    for name in names:
        refs.append((name, read_skill_file(skill_dir, name)))
    return refs


def current_outputs(run_dir: Path) -> str:
    parts = []
    for name in ["拆文报告.md", "情节节点.md", "写作手法.md", "_meta.json"]:
        path = run_dir / name
        if path.is_file():
            parts.append(f"### 当前文件：{name}\n\n{path.read_text(encoding='utf-8')}")
    return "\n\n".join(parts) or "（暂无已生成文件）"


def build_stage_prompt(
    *,
    stage: int,
    source: str,
    metrics: dict,
    run_dir: Path,
    skill_dir: Path,
    repair_errors: str = "",
) -> list[dict[str, str]]:
    refs = stage_references(skill_dir, stage, source)
    ref_text = "\n\n".join(
        f"===== 原版 Skill 文件：{name} =====\n{body}" for name, body in refs
    )
    targets = {
        2: ["拆文报告.md", "情节节点.md"],
        3: ["拆文报告.md"],
        4: ["拆文报告.md", "写作手法.md"],
        5: ["拆文报告.md"],
        6: ["拆文报告.md", "写作手法.md", "_meta.json"],
    }[stage]
    repair = f"\n\n上一轮验收失败，必须修正以下问题后重新输出完整文件：\n{repair_errors}\n" if repair_errors else ""
    instruction = f"""你正在原样执行 story-short-analyze v3.3.0 的 Stage {stage}。
必须遵守所附原版 SKILL.md 与 references 的契约，不能编造脚本指标。脚本实测指标如下：
{json.dumps(metrics, ensure_ascii=False, indent=2)}

原文如下：
<<<SOURCE>>>
{source}
<<<END SOURCE>>>

当前运行目录已有产物：
{current_outputs(run_dir)}
{repair}

本轮只完成 Stage {stage}，输出这些完整文件：{ '、'.join(targets) }。
每个文件严格使用以下协议，不要输出协议外解释：
<<<FILE: 文件名>>>
完整文件内容
<<<END FILE>>>
_meta.json 必须是合法 JSON。Stage 6 必须运行并满足输出契约中的全部字段；服务端会再执行原版 validate-short-output.js。
"""
    return [
        {"role": "system", "content": ref_text},
        {"role": "user", "content": instruction},
    ]


def write_meta_progress(run_dir: Path, stage: int, status: str, word_count: int) -> None:
    path = run_dir / "_meta.json"
    meta: dict = {}
    if path.is_file():
        try:
            meta = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            meta = {}
    meta.setdefault("version", "2.1")
    meta["word_count"] = word_count
    meta.setdefault("genre_detected", "通用短篇")
    meta.setdefault("created_at", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    completed = set(meta.get("stages_completed") or [])
    if status == "running":
        meta["last_stage_in_progress"] = stage
    else:
        completed.add(stage)
        meta["stages_completed"] = sorted(completed)
        meta["last_stage_in_progress"] = None
    path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")


def execute_analysis(
    *,
    job_id: str,
    title: str,
    source: str,
    data_dir: Path,
    skill_dir: Path,
    model: str,
    base_url: str,
    api_key: str,
    timeout: int = 300,
    progress: Callable[[str, dict], None] | None = None,
) -> dict:
    if not skill_dir.is_dir():
        raise SkillExecutionError(f"Skill 目录不存在：{skill_dir}")
    if not source.strip():
        raise SkillExecutionError("缺少拆文原文")

    root = data_dir / "skill-runs" / job_id
    book_dir = root / "拆文库" / safe_name(title)
    original_dir = book_dir / "原文"
    original_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    source_path = original_dir / "source.txt"
    source_path.write_text(source, encoding="utf-8")

    measure_script = skill_dir / "scripts" / "measure-short-metrics.js"
    validate_script = skill_dir / "scripts" / "validate-short-output.js"
    metrics = run_node_script(measure_script, "--json", str(source_path), timeout=120)
    word_count = int(metrics.get("total_chars") or len(source))

    def report(stage: int, message: str, extra: dict | None = None) -> None:
        if progress:
            payload = {"stage": stage, "message": message}
            if extra:
                payload.update(extra)
            progress(message, payload)

    for stage in range(2, 7):
        report(stage, f"正在执行原版 Skill Stage {stage}")
        write_meta_progress(book_dir, stage, "running", word_count)
        messages = build_stage_prompt(
            stage=stage,
            source=source,
            metrics=metrics,
            run_dir=book_dir,
            skill_dir=skill_dir,
        )
        result = chat_completion(
            base_url=base_url,
            api_key=api_key,
            model=model,
            messages=messages,
            timeout=timeout,
        )
        targets = {
            2: ["拆文报告.md", "情节节点.md"],
            3: ["拆文报告.md"],
            4: ["拆文报告.md", "写作手法.md"],
            5: ["拆文报告.md"],
            6: ["拆文报告.md", "写作手法.md", "_meta.json"],
        }[stage]
        files = extract_files(result["content"], targets)
        for name, content in files.items():
            if name == "_meta.json":
                try:
                    json.loads(content)
                except json.JSONDecodeError as exc:
                    raise SkillExecutionError(f"Stage 6 返回的 _meta.json 不合法：{exc}") from None
            (book_dir / name).write_text(content, encoding="utf-8")
        if stage < 6:
            write_meta_progress(book_dir, stage, "done", word_count)

    validation = run_node_script(validate_script, "--json", str(book_dir), timeout=120)
    if validation.get("ok") is not True:
        errors = "\n".join(validation.get("errors") or ["原版验收脚本未通过"])
        report(6, "验收未通过，正在按原版错误补修一次", {"validation": validation})
        messages = build_stage_prompt(
            stage=6,
            source=source,
            metrics=metrics,
            run_dir=book_dir,
            skill_dir=skill_dir,
            repair_errors=errors,
        )
        repaired = chat_completion(
            base_url=base_url,
            api_key=api_key,
            model=model,
            messages=messages,
            timeout=timeout,
        )
        files = extract_files(
            repaired["content"], ["拆文报告.md", "写作手法.md", "_meta.json"]
        )
        for name, content in files.items():
            (book_dir / name).write_text(content, encoding="utf-8")
        validation = run_node_script(validate_script, "--json", str(book_dir), timeout=120)
        if validation.get("ok") is not True:
            raise SkillExecutionError(
                "原版验收脚本仍未通过："
                + "\n".join(validation.get("errors") or [])[-3000:]
            )

    outputs = {}
    for name in ["拆文报告.md", "情节节点.md", "写作手法.md", "_meta.json"]:
        path = book_dir / name
        outputs[name] = path.read_text(encoding="utf-8") if path.is_file() else ""

    return {
        "simulated": False,
        "run_dir": str(book_dir),
        "metrics": metrics,
        "validation": validation,
        "files": outputs,
        "usage": result.get("usage", {}),
    }
