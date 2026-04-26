from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


StrategyType = Literal["honest", "noisy_honest", "lazy", "strategic", "attacker"]


@dataclass(frozen=True)
class AgentProfile:
    agent_id: int
    strategy: StrategyType


def default_strategy_mix(agent_id: int) -> StrategyType:
    mod = agent_id % 100
    if mod < 60:
        return "honest"
    if mod < 80:
        return "noisy_honest"
    if mod < 92:
        return "lazy"
    if mod < 98:
        return "strategic"
    return "attacker"

