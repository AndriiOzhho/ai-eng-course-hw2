"""LLM client for the answers: one OpenAI-compatible interface (OpenRouter), settings from config.toml.

What this module does:
- reads [llm] and [rag] of config.toml;
- one call: system prompt + sources + question, the answer as strict structured output (JSON schema);
- a timeout per request and its own retry loop with exponential backoff for errors that may pass
  (timeouts, connection errors, rate limits, 5xx); every retry is counted in LLMResponse.attempts;
- returns the raw answer, the tokens, the price and the time. The checks of the answer are in answer.py.
"""

import os
import time
import tomllib
from dataclasses import dataclass
from pathlib import Path

import openai
from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, ConfigDict

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.toml"

# Errors worth retrying: the request may succeed a moment later. Everything else (bad request, wrong key,
# unknown model) fails at once.
RETRYABLE = (openai.APITimeoutError, openai.APIConnectionError, openai.RateLimitError, openai.InternalServerError)


class Answer(BaseModel):
    """What the model must return."""
    model_config = ConfigDict(extra="forbid")
    found: bool             # false when the sources do not contain the answer
    answer: str             # short statements, each followed by the label of its source: [S1]
    citations: list[str]    # the labels of the sources used, e.g. ["S1", "S3"]


ANSWER_FORMAT = {"type": "json_schema", "json_schema": {"name": "answer", "strict": True, "schema": Answer.model_json_schema()}}


@dataclass(frozen=True)
class LLMConfig:
    model: str
    base_url: str
    api_key_env: str | None = None
    temperature: float | None = None   # None = not sent: some models (claude-haiku-5.5) do not accept it
    max_tokens: int = 500
    timeout_s: float = 60.0
    max_retries: int = 2
    price_in_per_1m: float = 0.0       # USD per 1M input tokens
    price_out_per_1m: float = 0.0      # USD per 1M output tokens
    extra_body: dict | None = None


@dataclass(frozen=True)
class RagConfig:
    retrieval: str
    k: int
    context_budget_tokens: int
    default_as_of: int | None
    prompt_version: str


def load_config(path: Path = CONFIG_PATH) -> tuple[LLMConfig, RagConfig]:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return LLMConfig(**data["llm"]), RagConfig(**data["rag"])


def load_judge_config(path: Path = CONFIG_PATH) -> LLMConfig:
    """The model that grades the answers in the evals ([judge] of config.toml)."""
    return LLMConfig(**tomllib.loads(path.read_text(encoding="utf-8"))["judge"])


def find_env() -> Path | None:
    """The .env of the repository, or the one of the workspace folder (lesson_3/), where the same key lives."""
    for base in (ROOT, ROOT.parent.parent):
        if (base / ".env").exists():
            return base / ".env"
    return None


@dataclass(frozen=True)
class LLMResponse:
    content: str                 # the raw text of the answer (JSON)
    finish_reason: str | None    # "length" means the answer was cut off by max_tokens
    input_tokens: int
    output_tokens: int
    cost_usd: float
    latency_s: float             # the whole call, retries and backoff included
    attempts: int                # 1 = succeeded on the first try


class LLMClient:
    def __init__(self, config: LLMConfig):
        self.config = config
        key = "not-needed"
        if config.api_key_env:
            env = find_env()
            if env:
                load_dotenv(env)
            key = os.getenv(config.api_key_env)
            if not key:
                raise SystemExit(f"{config.api_key_env} is missing: copy .env.example to .env and set it")
        self._client = OpenAI(base_url=config.base_url, api_key=key, timeout=config.timeout_s, max_retries=0)

    def complete(self, messages: list[dict], schema: dict | None = None, max_tokens: int | None = None) -> LLMResponse:
        """`schema` = the response_format of the call (default: the answer of the bot); the judge passes its own."""
        c = self.config
        start = time.perf_counter()
        for attempt in range(1, c.max_retries + 2):
            try:
                extra = {} if c.temperature is None else {"temperature": c.temperature}
                r = self._client.chat.completions.create(
                    model=c.model, messages=messages, max_tokens=max_tokens or c.max_tokens,
                    response_format=schema or ANSWER_FORMAT, extra_body=c.extra_body, **extra)
            except RETRYABLE:
                if attempt > c.max_retries:
                    raise
                time.sleep(2 ** (attempt - 1))                  # 1 s, 2 s, ...
                continue
            tokens_in = r.usage.prompt_tokens if r.usage else 0
            tokens_out = r.usage.completion_tokens if r.usage else 0
            cost = (tokens_in * c.price_in_per_1m + tokens_out * c.price_out_per_1m) / 1_000_000
            return LLMResponse(content=r.choices[0].message.content or "", finish_reason=r.choices[0].finish_reason,
                               input_tokens=tokens_in, output_tokens=tokens_out, cost_usd=cost,
                               latency_s=time.perf_counter() - start, attempts=attempt)
        raise AssertionError("unreachable")
