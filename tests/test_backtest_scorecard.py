from datetime import date

from faultline.evaluation.scorecard import usable


def test_only_a_scan_from_before_the_cutoff_counts():
    cut = date(2025, 1, 1)
    assert usable({"date": "2024-12-23T14:27:33Z", "score": 7.7}, cut) == (7.7, "2024-12-23")
    assert usable({"date": "2025-01-01", "score": 7.7}, cut) is None
    assert usable({"date": "2025-01-20", "score": 7.7}, cut) is None
    assert usable({"score": 7.7}, cut) is None
    assert usable({"date": "2024-12-23", "score": -1}, cut) is None
