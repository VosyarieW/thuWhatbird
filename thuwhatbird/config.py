from dataclasses import dataclass, field
from typing import Optional


@dataclass
class LLMConfig:
    provider: str = "openai"
    model: str = "gpt-4o-mini"
    api_key_env: str = "OPENAI_API_KEY"
    temperature: float = 0.3


@dataclass
class RecognitionConfig:
    confidence_threshold: float = 0.70
    max_candidates: int = 5
    max_turns: int = 10


@dataclass
class DataConfig:
    birds_file: str = "data/birds.json"
    questions_file: str = "data/questions.json"


@dataclass
class DisplayConfig:
    show_confidence_bar: bool = True
    show_reasons: bool = True
    emoji_enabled: bool = False


@dataclass
class AppConfig:
    name: str = "THUWhatBird"
    version: str = "0.1.0"
    language: str = "zh-CN"
    llm: LLMConfig = field(default_factory=LLMConfig)
    recognition: RecognitionConfig = field(default_factory=RecognitionConfig)
    data: DataConfig = field(default_factory=DataConfig)
    display: DisplayConfig = field(default_factory=DisplayConfig)
