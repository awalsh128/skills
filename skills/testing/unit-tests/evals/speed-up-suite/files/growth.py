"""Simulates a colony growing day by day."""

import random
from dataclasses import dataclass

STEPS_PER_DAY = 120_000


@dataclass
class Report:
    daily: list[float]
    peak: float
    total: float


def simulate(days: int, seed: int) -> Report:
    if days < 1:
        raise ValueError("days must be at least 1")
    rng = random.Random(seed)
    size = 1.0
    daily = []
    for _ in range(days):
        for _ in range(STEPS_PER_DAY):
            size += size * (1 - size / 1000) * 0.000001 * rng.random()
        daily.append(size)
    return Report(daily=daily, peak=max(daily), total=sum(daily))


def chart(report: Report) -> str:
    points = " ".join(f"{day},{1000 - size:.1f}" for day, size in enumerate(report.daily))
    return f'<svg xmlns="http://www.w3.org/2000/svg"><polyline points="{points}"/></svg>'
