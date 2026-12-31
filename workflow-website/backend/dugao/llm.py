from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any


class ModelNotConfigured(RuntimeError):
    pass


class ModelCallError(RuntimeError):
    pass


def chat_completion(
    *,
    base_url: str,
    api_key: str,
    model: str,
    messages: list[dict[str, str]],
    params: dict[str, Any] | None = None,
    timeout: int = 300,
) -> dict[str, Any]:
    if not base_url or not api_key:
        raise ModelNotConfigured("服务端尚未配置模型地址或密钥")
    if not model:
        raise ModelNotConfigured("该节点尚未配置模型 ID")

    url = base_url.rstrip("/")
    if not url.endswith("/chat/completions"):
        url += "/chat/completions"

    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "stream": False,
    }
    for key, value in (params or {}).items():
        if value is not None:
            payload[key] = value

    req = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        # 不回显请求体、密钥或上游可能返回的敏感正文。
        raise ModelCallError(f"模型网关返回 HTTP {exc.code}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise ModelCallError("无法连接模型网关或请求超时") from None

    try:
        data = json.loads(raw)
        content = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError, json.JSONDecodeError):
        raise ModelCallError("模型网关返回格式不符合 Chat Completions 契约") from None

    usage = data.get("usage") if isinstance(data, dict) else None
    return {"content": content or "", "usage": usage or {}, "raw_model": model}
