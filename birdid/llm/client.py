"""DeepSeek client (OpenAI-compatible)."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from ..limits import WindowLimit
from .resilience import BudgetExceeded

try:
    from openai import OpenAI
except ImportError:  # pragma: no cover
    OpenAI = None


def _decode_env(raw: bytes) -> str:
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        return raw.decode("utf-16")
    return raw.decode("utf-8-sig", errors="ignore")


def load_env() -> None:
    """Load a minimal .env file from the project root if present.

    Handles both UTF-8 (with/without BOM) and UTF-16 (PowerShell default).
    """
    env_path = Path(__file__).resolve().parents[2] / ".env"
    if not env_path.exists():
        return
    text = _decode_env(env_path.read_bytes())
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip())


class DeepSeekClient:
    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        budget: WindowLimit | None = None,
    ):
        load_env()
        self.api_key = api_key or os.environ.get("DEEPSEEK_API_KEY")
        self.model = model or os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")
        self.base_url = base_url or os.environ.get(
            "DEEPSEEK_BASE_URL", "https://api.deepseek.com"
        )
        self.budget = budget
        self._client = None
        if OpenAI is not None and self.api_key:
            self._client = OpenAI(
                api_key=self.api_key, timeout=15.0, max_retries=0 if budget is not None else 1,
                base_url=self.base_url,
            )

    @property
    def available(self) -> bool:
        return self._client is not None

    def _create(self, prompt: str, temperature: float, json_mode: bool):
        kwargs = dict(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=temperature,
        )
        if self.budget is not None:
            if self.budget.retry_after("model"):
                raise BudgetExceeded
            kwargs["max_tokens"] = 1024
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        return self._client.chat.completions.create(**kwargs)

    def chat(self, prompt: str, temperature: float = 0.2) -> str:
        if not self.available:
            raise RuntimeError("DeepSeek client not configured (set DEEPSEEK_API_KEY)")
        resp = self._create(prompt, temperature, json_mode=False)
        return resp.choices[0].message.content.strip()

    def chat_json(self, prompt: str, temperature: float = 0.2, retries: int = 1) -> Any:
        if not self.available:
            raise RuntimeError("DeepSeek client not configured (set DEEPSEEK_API_KEY)")
        last_err = None
        attempts = 1 if self.budget is not None else retries + 1
        for _ in range(attempts):
            resp = self._create(prompt, temperature, json_mode=True)
            text = resp.choices[0].message.content.strip()
            try:
                return self._parse_json(text)
            except Exception as e:  # noqa: BLE001
                last_err = e
                continue
        raise last_err

    @staticmethod
    def _parse_json(text: str) -> Any:
        text = text.strip()
        if text.startswith("```"):
            text = text.strip("`")
            if text.startswith("json"):
                text = text[4:]
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1:
            text = text[start : end + 1]
        return json.loads(text)
