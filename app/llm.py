"""Thin wrapper around any OpenAI-compatible chat API, with JSON-schema validation, retry and usage tracking."""
import json
import re
import time
from dataclasses import dataclass, field
from typing import Type, TypeVar

from openai import OpenAI
from pydantic import BaseModel, ValidationError

from . import config, observability

T = TypeVar("T", bound=BaseModel)
_client: OpenAI | None = None


def client() -> OpenAI:
    global _client
    if _client is None:
        # max_retries handles 429 rate limits / transient errors with exponential backoff
        _client = OpenAI(base_url=config.LLM_BASE_URL, api_key=config.LLM_API_KEY or "not-needed", max_retries=5,
                         timeout=60)
    return _client


@dataclass
class Usage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    latency_ms: int = 0
    attempts: int = 0
    errors: list[str] = field(default_factory=list)

    def add(self, resp, latency_ms: int) -> None:
        if getattr(resp, "usage", None):
            self.prompt_tokens += resp.usage.prompt_tokens or 0
            self.completion_tokens += resp.usage.completion_tokens or 0
        self.latency_ms += latency_ms
        self.attempts += 1

    def cost_usd(self, model: str) -> float:
        p_in, p_out = config.PRICE_SMALL if model == config.LLM_SMALL_MODEL else config.PRICE_LARGE
        return (self.prompt_tokens * p_in + self.completion_tokens * p_out) / 1_000_000

    def trace_fields(self, model: str) -> dict:
        """Token usage and cost in the shape the tracing backend expects."""
        return {"usage_details": {"input": self.prompt_tokens, "output": self.completion_tokens},
                "cost_details": {"total": self.cost_usd(model)}}


def _trace_name(schema: type) -> str:
    return "llm." + re.sub(r"(?<!^)(?=[A-Z])", "_", schema.__name__).lower()


def _extract_json(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[text.find("{"):]
    start, end = text.find("{"), text.rfind("}")
    return text[start:end + 1] if start != -1 and end != -1 else text


def chat_json(messages: list[dict], schema: Type[T], model: str | None = None, temperature: float = 0.0,
              max_attempts: int = 2) -> tuple[T, Usage]:
    """Call the model in JSON mode and validate against `schema`.
    On invalid output, the validation error is sent back to the model once; then we raise.
    Each call is traced as one generation (model, prompt version, tokens, cost, latency, errors)."""
    model = model or config.LLM_MODEL
    usage = Usage()
    msgs = list(messages)
    last_err = None
    version = observability.prompt_version(messages)
    with observability.observe(_trace_name(schema), as_type="generation", model=model, version=version,
                               input=observability.content(messages),
                               model_parameters={"temperature": temperature},
                               metadata={"prompt_version": version, "schema": schema.__name__}) as gen:
        for _ in range(max_attempts):
            t0 = time.perf_counter()
            resp = client().chat.completions.create(
                model=model, messages=msgs, temperature=temperature, response_format={"type": "json_object"},
            )
            usage.add(resp, int((time.perf_counter() - t0) * 1000))
            content = resp.choices[0].message.content or ""
            try:
                result = schema.model_validate(json.loads(_extract_json(content)))
            except (json.JSONDecodeError, ValidationError) as e:
                last_err = str(e)[:500]
                usage.errors.append(last_err)
                msgs = msgs + [
                    {"role": "assistant", "content": content},
                    {"role": "user", "content": f"Your output was invalid: {last_err}\nReturn ONLY corrected JSON."},
                ]
                continue
            gen.update(output=observability.content(result.model_dump()), **usage.trace_fields(model),
                       metadata={"prompt_version": version, "schema": schema.__name__, "attempts": usage.attempts,
                                 "latency_ms": usage.latency_ms, "validation_errors": len(usage.errors)})
            return result, usage
        gen.update(**usage.trace_fields(model))
        raise ValueError(f"LLM output failed schema validation after {max_attempts} attempts: {last_err}")
