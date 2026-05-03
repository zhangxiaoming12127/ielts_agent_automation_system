from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta


@dataclass
class SRSState:
    interval_days: int
    ease: float
    reps: int
    lapses: int


@dataclass
class SRSResult:
    interval_days: int
    ease: float
    reps: int
    lapses: int
    due_date: str


def review_card(state: SRSState, quality: int, today: date | None = None) -> SRSResult:
    """
    简化版 SM-2。
    quality:
      0-2: 失败，重置复习间隔
      3: 勉强记住
      4: 正常记住
      5: 轻松记住
    """
    if quality < 0 or quality > 5:
        raise ValueError("quality must be between 0 and 5")

    today = today or date.today()
    ease = max(1.3, state.ease + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02)))

    if quality < 3:
        reps = 0
        lapses = state.lapses + 1
        interval = 1
    else:
        reps = state.reps + 1
        lapses = state.lapses
        if reps == 1:
            interval = 1
        elif reps == 2:
            interval = 3
        else:
            interval = max(1, round(state.interval_days * ease))

    due = today + timedelta(days=interval)
    return SRSResult(
        interval_days=interval,
        ease=round(ease, 2),
        reps=reps,
        lapses=lapses,
        due_date=due.isoformat(),
    )
