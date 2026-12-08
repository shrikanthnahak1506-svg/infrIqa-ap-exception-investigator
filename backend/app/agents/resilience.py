"""Self-healing LLM calls: retry, model fallback, deterministic last resort (Task 16).

Every agent call goes through `call_with_fallback`. For each model in the chain:
- transient errors (rate limits, timeouts, dropped connections) are retried with
  exponential backoff;
- any other error (bad request, provider bug) skips straight to the next model.
If every model fails, the caller gets an outcome with `response=None` and uses its
deterministic evidence-cited text instead. Callers never see a provider exception.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from app.agents.llm import LLMResponse
from app.routing import ModelSpec

DETERMINISTIC_MODEL = "deterministic"


class TransientLLMError(Exception):
    """Rate limit, timeout or 5xx from a provider. Safe to retry."""


TRANSIENT_ERRORS: tuple[type[BaseException], ...] = (TransientLLMError, TimeoutError, ConnectionError)


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 3  # per model, including the first try
    base_delay_s: float = 0.5
    max_delay_s: float = 8.0

    def delay(self, attempt: int) -> float:
        """Backoff before retry number `attempt` (1-based)."""
        return min(self.base_delay_s * 2 ** (attempt - 1), self.max_delay_s)


@dataclass(frozen=True)
class CallOutcome:
    response: LLMResponse | None
    spec: ModelSpec | None  # the model that answered; None if all failed
    attempts: int
    retried: bool
    switched: bool
    errors: list[str] = field(default_factory=list)

    @property
    def model(self) -> str:
        return self.spec.llm.name if self.spec else DETERMINISTIC_MODEL

    @property
    def degraded(self) -> bool:
        return self.retried or self.switched or self.response is None

    @property
    def tokens(self) -> int:
        return self.response.total_tokens if self.response else 0

    @property
    def cost(self) -> float:
        return self.spec.cost(self.tokens) if self.spec else 0.0


def call_with_fallback(
    chain: Sequence[ModelSpec],
    system: str,
    prompt: str,
    policy: RetryPolicy,
    sleep: Callable[[float], None] = time.sleep,
) -> CallOutcome:
    attempts = 0
    retried = False
    errors: list[str] = []

    for index, spec in enumerate(chain):
        for attempt in range(1, policy.max_attempts + 1):
            attempts += 1
            try:
                response = spec.llm.complete(system, prompt)
            except TRANSIENT_ERRORS as exc:
                errors.append(_describe(spec, exc))
                if attempt < policy.max_attempts:
                    retried = True
                    sleep(policy.delay(attempt))
                    continue
                break  # retries exhausted, try the next model
            except Exception as exc:  # noqa: BLE001 - provider errors must never crash the pipeline
                errors.append(_describe(spec, exc))
                break  # not retryable, try the next model
            return CallOutcome(response, spec, attempts, retried, switched=index > 0, errors=errors)

    return CallOutcome(None, None, attempts, retried, switched=len(chain) > 1, errors=errors)


def _describe(spec: ModelSpec, exc: BaseException) -> str:
    return f"{spec.llm.name}: {type(exc).__name__}: {exc}"[:200]
