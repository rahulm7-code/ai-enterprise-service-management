"""Pure, deterministic resolution-SLA rules (all inputs are naive UTC DATETIME2(3))."""

from datetime import datetime, timedelta
from typing import Literal

SlaState = Literal["PROVISIONAL", "ON_TRACK", "APPROACHING", "BREACHED", "MET", "MISSED"]
SLA_STATES: tuple[SlaState, ...] = (
    "PROVISIONAL", "ON_TRACK", "APPROACHING", "BREACHED", "MET", "MISSED",
)
APPROACHING_WINDOW = timedelta(hours=1)


def classify_sla(
    review_required: bool, due: datetime, resolved: datetime | None, as_of: datetime,
) -> SlaState:
    if review_required:
        return "PROVISIONAL"
    if resolved is not None:
        return "MET" if resolved <= due else "MISSED"
    if as_of > due:
        return "BREACHED"
    if due - as_of <= APPROACHING_WINDOW:
        return "APPROACHING"
    return "ON_TRACK"


def deadline_delta(due: datetime, resolved: datetime | None, as_of: datetime) -> float:
    """Positive = time left (or early resolution); negative = time overdue (or late)."""
    return round((due - (resolved if resolved is not None else as_of)).total_seconds(), 3)


def met_rate_pct(met: int, missed: int) -> float | None:
    completed = met + missed
    return round(100 * met / completed, 2) if completed else None
