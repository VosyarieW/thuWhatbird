from openai import OpenAI
from typing import Optional
from thuwhatbird.config import AppConfig


class OpenAIClient:
    def __init__(self, config: Optional[AppConfig] = None):
        self.config = config or AppConfig()
        self.client = OpenAI(
            api_key=self._get_api_key(),
        )

    def _get_api_key(self) -> str:
        import os
        return os.environ.get(self.config.llm.api_key_env, "")

    def chat(self, prompt: str) -> str:
        response = self.client.chat.completions.create(
            model=self.config.llm.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=self.config.llm.temperature,
        )
        return response.choices[0].message.content.strip()
