from __future__ import annotations

import json
import os
import urllib.request
from typing import Any


class LLMConfigurationError(RuntimeError):
    pass


class OpenAICompatibleClient:
    def __init__(self) -> None:
        self.base = os.getenv("MODELING_LAB_API_BASE", "").rstrip("/")
        self.key = os.getenv("MODELING_LAB_API_KEY", "")
        self.model = os.getenv("MODELING_LAB_MODEL", "")
        if not self.base or not self.model:
            raise LLMConfigurationError("请设置 MODELING_LAB_API_BASE 和 MODELING_LAB_MODEL；需要认证时设置 MODELING_LAB_API_KEY。")

    def complete(self, system: str, user: str, json_only: bool = False, timeout: int = 240) -> str:
        body: dict[str, Any] = {"model": self.model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}], "temperature": 0.1}
        if json_only:
            body["response_format"] = {"type": "json_object"}
        req = urllib.request.Request(self.base + "/chat/completions", data=json.dumps(body, ensure_ascii=False).encode(), headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.key}"}, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as response:
            payload = json.loads(response.read().decode())
        return payload["choices"][0]["message"]["content"]

    def json(self, system: str, user: str) -> Any:
        text = self.complete(system + "\n只输出一个合法 JSON 对象，不要 Markdown 围栏。", user, True)
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            start, end = text.find("{"), text.rfind("}")
            if start >= 0 and end > start:
                return json.loads(text[start:end + 1])
            raise
