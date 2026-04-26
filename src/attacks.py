from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AttackConfig:
    attacker_share: float = 0.0
    mode: str = "mixed_ballot_and_bad_mouthing"
    warmup_periods: int = 10


def parse_attack_shares(shares_arg: str) -> list[float]:
    shares = [float(x.strip()) for x in shares_arg.split(",") if x.strip()]
    cleaned = sorted(set(max(0.0, min(1.0, v)) for v in shares))
    return cleaned

