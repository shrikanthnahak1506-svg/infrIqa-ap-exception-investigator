"""Provider-agnostic LLM interface and a deterministic fake for tests (Task 7).

Real providers (OpenAI, Anthropic, etc.) implement `LLM`. Nothing in the swarm
imports a vendor SDK.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from app.agents import explain


def count_tokens(text: str) -> int:
    """Cheap token estimate (about 4 characters per token)."""
    return max(1, len(text) // 4)


@dataclass(frozen=True)
class LLMResponse:
    text: str
    input_tokens: int
    output_tokens: int

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


class LLM(Protocol):
    name: str

    def complete(self, system: str, prompt: str) -> LLMResponse: ...


Responder = Callable[[str, explain.Facts], str]


def parse_prompt(prompt: str) -> tuple[str, explain.Facts]:
    """Prompts are `TASK: <name>\\nFACTS: <json>`."""
    task_line, facts_line = prompt.split("\n", 1)
    return task_line.removeprefix("TASK: ").strip(), json.loads(facts_line.removeprefix("FACTS: "))


class FakeLLM:
    """Deterministic stand-in. Optionally override answers per task with `responder`."""

    def __init__(self, name: str = "fake-llm", responder: Responder | None = None) -> None:
        self.name = name
        self._responder = responder
        self.calls: list[tuple[str, str]] = []

    def complete(self, system: str, prompt: str) -> LLMResponse:
        self.calls.append((system, prompt))
        task, facts = parse_prompt(prompt)
        text = self._responder(task, facts) if self._responder else self._default(task, facts)
        return LLMResponse(text=text, input_tokens=count_tokens(system + prompt), output_tokens=count_tokens(text))

    @staticmethod
    def _default(task: str, facts: explain.Facts) -> str:
        if task == "root_cause":
            return json.dumps(
                {
                    "root_cause_summary": explain.deterministic_summary(facts),
                    "confidence_score": explain.CONFIDENCE_BY_TYPE[facts["exception_type"]],
                }
            )
        if task == "route_rationale":
            return explain.routing_rationale(facts, facts["department"])
        if task == "draft":
            return explain.draft_communication(facts, facts["summary"], facts["action"])
        raise ValueError(f"unknown task {task!r}")
