from __future__ import annotations

import json
import os
import urllib.request
from typing import Any


class LLMConfigurationError(RuntimeError):
    pass


class OpenAICompatibleClient:
    """无第三方 SDK 的 OpenAI 兼容适配器；密钥只从环境变量读取。"""

    def __init__(self) -> None:
        self.base = os.getenv("MODELING_LAB_API_BASE", "").rstrip("/")
        self.key = os.getenv("MODELING_LAB_API_KEY", "")
        self.model = os.getenv("MODELING_LAB_MODEL", "")
        if not self.base or not self.model:
            raise LLMConfigurationError(
                "通用新题需要设置 MODELING_LAB_API_BASE 和 MODELING_LAB_MODEL；"
                "如服务需要认证，再设置 MODELING_LAB_API_KEY。内置演示和已注册赛题不需要 API。"
            )

    def complete(self, system: str, user: str, json_only: bool = False, timeout: int = 180) -> str:
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        body: dict[str, Any] = {"model": self.model, "messages": messages, "temperature": 0.1}
        if json_only:
            body["response_format"] = {"type": "json_object"}
        request = urllib.request.Request(
            self.base + "/chat/completions",
            data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.key}"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
        return payload["choices"][0]["message"]["content"]

    def json(self, system: str, user: str) -> Any:
        text = self.complete(system + "\n必须只输出合法 JSON，不要使用 Markdown 代码围栏。", user, json_only=True)
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            start, end = text.find("{"), text.rfind("}")
            if start >= 0 and end > start:
                return json.loads(text[start : end + 1])
            raise
