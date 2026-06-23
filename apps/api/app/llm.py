import json
from typing import Any

import httpx

from app.schemas import LLMConfig


class ModelUnavailableError(RuntimeError):
    pass


class ModelOutputError(RuntimeError):
    pass


class OpenAICompatibleClient:
    def __init__(self, config: LLMConfig, timeout: float = 240.0) -> None:
        self.config = config
        self.timeout = timeout

    @property
    def chat_url(self) -> str:
        base_url = self.config.base_url.rstrip("/")
        if base_url.endswith("/v1"):
            return f"{base_url}/chat/completions"
        return f"{base_url}/v1/chat/completions"

    def test(self) -> str:
        if self.config.base_url == "mock://local":
            return "本地测试模型可用。"
        if self.config.base_url.startswith("mock://"):
            raise ModelUnavailableError("测试模型不可用。")

        payload = {
            "model": self.config.model,
            "messages": [
                {"role": "system", "content": "You are a JSON-only assistant."},
                {"role": "user", "content": 'Return exactly {"ok": true} as JSON.'},
            ],
            "temperature": 0,
            "max_tokens": 32,
        }
        self._post(payload)
        return "模型接口连通。"

    def complete_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        payload = {
            "model": self.config.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.3,
            "response_format": {"type": "json_object"},
        }
        data = self._post(payload)
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ModelOutputError("模型响应缺少 message.content。") from exc
        return parse_json_content(content)

    def _post(self, payload: dict[str, Any]) -> dict[str, Any]:
        headers = {"Content-Type": "application/json"}
        if self.config.api_key:
            headers["Authorization"] = f"Bearer {self.config.api_key}"
        try:
            response = httpx.post(self.chat_url, json=payload, headers=headers, timeout=self.timeout)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPError as exc:
            raise ModelUnavailableError(f"无法连接本地模型接口：{exc}") from exc
        except json.JSONDecodeError as exc:
            raise ModelOutputError("模型接口返回的不是 JSON。") from exc


def parse_json_content(content: str) -> dict[str, Any]:
    text = content.strip()
    if text.startswith("```"):
        lines = [line for line in text.splitlines() if not line.strip().startswith("```")]
        text = "\n".join(lines).strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ModelOutputError("模型输出不是合法 JSON。") from exc
    if not isinstance(data, dict):
        raise ModelOutputError("模型输出必须是 JSON object。")
    return data
