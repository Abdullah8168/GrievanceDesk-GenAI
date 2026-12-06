"""AI observability with Langfuse.

Every LLM generation and every routing-agent tool call is traced with the model, prompt version, latency, token
usage, cost and errors. Tracing is a no-op when the Langfuse keys are not set, and a tracing failure never breaks a
request: it is logged and the request continues.

Prompt versions are short content hashes of the fixed part of a prompt (system prompt, few-shot examples and tool
specs), so a version changes automatically whenever a prompt is edited.

Privacy: complaint text and model outputs are only sent when LANGFUSE_CAPTURE_CONTENT=true (synthetic demo data);
otherwise only metadata is recorded.
"""
import hashlib
import json
import logging
from contextlib import contextmanager
from typing import Any, Iterator

from . import config

log = logging.getLogger(__name__)
_client = None
_init_failed = False


def prompt_version(messages: list[dict]) -> str:
    """Content hash of every message except the final user input."""
    fixed = messages[:-1] if len(messages) > 1 else messages
    blob = json.dumps(fixed, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:10]


def enabled() -> bool:
    return bool(config.LANGFUSE_PUBLIC_KEY and config.LANGFUSE_SECRET_KEY)


def content(value: Any) -> Any:
    """Return the value only when content capture is enabled."""
    return value if config.LANGFUSE_CAPTURE_CONTENT else None


def _get_client():
    global _client, _init_failed
    if _client is None and not _init_failed and enabled():
        try:
            from langfuse import Langfuse
            _client = Langfuse(public_key=config.LANGFUSE_PUBLIC_KEY, secret_key=config.LANGFUSE_SECRET_KEY,
                               host=config.LANGFUSE_HOST, release=config.APP_VERSION, environment=config.APP_ENV)
        except Exception as e:  # noqa: BLE001 - observability must never stop the app
            _init_failed = True
            log.warning("Langfuse tracing disabled: %s", e)
    return _client


class Observation:
    """Handle for the current trace observation; every method is safe when tracing is off."""

    def __init__(self, obs=None):
        self._obs = obs

    def update(self, **fields) -> None:
        if self._obs is None:
            return
        try:
            self._obs.update(**fields)
        except Exception as e:  # noqa: BLE001
            log.debug("trace update failed: %s", e)


@contextmanager
def observe(name: str, as_type: str = "span", **fields) -> Iterator[Observation]:
    """Trace the enclosed block as a Langfuse observation (span, generation, agent or tool).
    Exceptions from the block are recorded as errors and re-raised unchanged."""
    lf = _get_client()
    cm = None
    if lf is not None:
        try:
            cm = lf.start_as_current_observation(name=name, as_type=as_type, **fields)
            handle = Observation(cm.__enter__())
        except Exception as e:  # noqa: BLE001
            log.debug("trace start failed: %s", e)
            cm = None
    if cm is None:
        yield Observation()
        return
    try:
        yield handle
    except BaseException as e:
        handle.update(level="ERROR", status_message=str(e)[:300])
        _exit(cm, e)
        raise
    _exit(cm, None)


def _exit(cm, exc: BaseException | None) -> None:
    try:
        cm.__exit__(type(exc) if exc else None, exc, exc.__traceback__ if exc else None)
    except Exception as e:  # noqa: BLE001
        log.debug("trace end failed: %s", e)


def flush() -> None:
    """Send buffered traces (called on shutdown)."""
    if _client is not None:
        try:
            _client.flush()
        except Exception as e:  # noqa: BLE001
            log.warning("Langfuse flush failed: %s", e)
