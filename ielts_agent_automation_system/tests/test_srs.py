from datetime import date

from app.srs import SRSState, review_card


def test_failed_review_resets_reps():
    result = review_card(SRSState(interval_days=10, ease=2.5, reps=5, lapses=0), 2, date(2026, 1, 1))
    assert result.reps == 0
    assert result.interval_days == 1
    assert result.lapses == 1
    assert result.due_date == "2026-01-02"


def test_successful_reviews_grow_interval():
    first = review_card(SRSState(interval_days=0, ease=2.5, reps=0, lapses=0), 5, date(2026, 1, 1))
    assert first.reps == 1
    assert first.interval_days == 1

    second = review_card(SRSState(interval_days=1, ease=first.ease, reps=1, lapses=0), 5, date(2026, 1, 2))
    assert second.reps == 2
    assert second.interval_days == 3

    third = review_card(SRSState(interval_days=3, ease=second.ease, reps=2, lapses=0), 5, date(2026, 1, 5))
    assert third.reps == 3
    assert third.interval_days >= 7
