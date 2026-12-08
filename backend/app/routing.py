"""Tiered model routing and cost accounting (Task 10).

Tier 0: Python rules, zero LLM cost (match gate, redaction).
Tier 1: lightweight model for routine text (ownership rationale).
Tier 2: reasoning model, used only on exceptions (root cause, drafting).

Prices are illustrative defaults in USD per 1,000 tokens. Override them with real
provider pricing before reporting benchmark numbers.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from app.agents.llm import LLM


class Tier(str, Enum):
    TIER_0 = "TIER_0_DETERMINISTIC"
    TIER_1 = "TIER_1_LIGHT"
    TIER_2 = "TIER_2_REASONING"


class Task(str, Enum):
    MATCH = "match"
    REDACT = "redact"
    ROUTE_OWNERSHIP = "route_ownership"
    ROOT_CAUSE = "root_cause"
    DRAFT = "draft"


TASK_TIER: dict[Task, Tier] = {
    Task.MATCH: Tier.TIER_0,
    Task.REDACT: Tier.TIER_0,
    Task.ROUTE_OWNERSHIP: Tier.TIER_1,
    Task.ROOT_CAUSE: Tier.TIER_2,
    Task.DRAFT: Tier.TIER_2,
}

DEFAULT_PRICE_PER_1K: dict[Tier, float] = {
    Tier.TIER_0: 0.0,
    Tier.TIER_1: 0.0004,
    Tier.TIER_2: 0.012,
}

# Output tokens assumed for a single naive "send everything to the big model" call.
NAIVE_OUTPUT_TOKENS = 300


@dataclass(frozen=True)
class ModelSpec:
    tier: Tier
    llm: LLM | None
    price_per_1k: float

    def cost(self, tokens: int) -> float:
        return tokens / 1000 * self.price_per_1k


class ModelRouter:
    def __init__(self, light: LLM, reasoning: LLM, prices: dict[Tier, float] | None = None) -> None:
        self.light = light
        self.reasoning = reasoning
        self.prices = {**DEFAULT_PRICE_PER_1K, **(prices or {})}

    def spec_for(self, task: Task) -> ModelSpec:
        tier = TASK_TIER[task]
        llm = {Tier.TIER_0: None, Tier.TIER_1: self.light, Tier.TIER_2: self.reasoning}[tier]
        return ModelSpec(tier=tier, llm=llm, price_per_1k=self.prices[tier])

    def chain_for(self, task: Task) -> list[ModelSpec]:
        """Models to try in order. Reasoning tasks fall back to the light model."""
        primary = self.spec_for(task)
        if primary.tier is Tier.TIER_0:
            return []
        if primary.tier is Tier.TIER_2:
            return [primary, ModelSpec(tier=Tier.TIER_1, llm=self.light, price_per_1k=self.prices[Tier.TIER_1])]
        return [primary]

    def naive_cost(self, tokens: int) -> float:
        """Cost if the same tokens all went to the reasoning model."""
        return tokens / 1000 * self.prices[Tier.TIER_2]

    @property
    def model_label(self) -> str:
        return f"tiered({self.light.name}/{self.reasoning.name})"
