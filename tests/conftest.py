"""Fixtures shared by the test modules."""

import pytest

import cgee.pilot


@pytest.fixture
def short_gaps(monkeypatch: pytest.MonkeyPatch) -> None:
    """Shorten the varied, high and constant loads' gaps so their tests take a fraction of a second."""
    monkeypatch.setattr(cgee.pilot, "REPLAY_GAP_S", (0.01, 0.02))
    monkeypatch.setattr(cgee.pilot, "IDLE_GAP_S", (0.0, 0.02))
