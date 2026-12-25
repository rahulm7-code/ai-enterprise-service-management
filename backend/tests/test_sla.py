"""Deterministic deadline boundaries independent of SQL Server or the wall clock."""

from datetime import datetime, timedelta

import pytest

from app.services.sla_logic import classify_sla, deadline_delta, met_rate_pct

NOW = datetime(2026, 12, 24, 18)
MS = timedelta(milliseconds=1)
HOUR = timedelta(hours=1)


@pytest.mark.parametrize(
    "review,due,resolved,expected",
    [
        (True, NOW + HOUR, None, "PROVISIONAL"),
        (True, NOW - MS, None, "PROVISIONAL"),
        (False, NOW + HOUR + MS, None, "ON_TRACK"),
        (False, NOW + HOUR, None, "APPROACHING"),
        (False, NOW + MS, None, "APPROACHING"),
        (False, NOW, None, "APPROACHING"),
        (False, NOW - MS, None, "BREACHED"),
        (False, NOW - HOUR, NOW - HOUR - MS, "MET"),
        (False, NOW - HOUR, NOW - HOUR, "MET"),
        (False, NOW - HOUR, NOW - HOUR + MS, "MISSED"),
        (False, NOW - HOUR, None, "BREACHED"),
    ],
)
def test_sla_state(review, due, resolved, expected):
    assert classify_sla(review, due, resolved, NOW) == expected


@pytest.mark.parametrize(
    "due,resolved,expected",
    [
        (NOW + HOUR, None, 3600.0),
        (NOW, None, 0.0),
        (NOW - MS, None, -0.001),
        (NOW - HOUR, NOW - HOUR - MS, 0.001),
        (NOW - HOUR, NOW - HOUR, 0.0),
        (NOW - HOUR, NOW - HOUR + MS, -0.001),
    ],
)
def test_deadline_delta(due, resolved, expected):
    assert deadline_delta(due, resolved, NOW) == expected


@pytest.mark.parametrize(
    "met,missed,expected",
    [(0, 0, None), (1, 0, 100.0), (0, 1, 0.0), (1, 1, 50.0), (2, 1, 66.67)],
)
def test_met_rate(met, missed, expected):
    assert met_rate_pct(met, missed) == expected
