from datetime import date, timedelta

import pytest

from faultline.evaluation import compare as c


def row(abandoned, **values):
    base = {col: None for col in c.COMPONENTS.values()}
    return {
        **base,
        "score": 50.0,
        "graph_terms_included": False,
        "dependency_risk": None,
        "open_advisories": 0,
        "status": "scored",
        "release_recency_days": None,
        "abandoned": abandoned,
        **values,
    }


def test_periods_are_the_locked_split():
    assert [str(d) for d in c.TUNE] == [
        "2023-10-01",
        "2024-01-01",
        "2024-04-01",
        "2024-07-01",
        "2024-10-01",
    ]
    assert [str(d) for d in c.REPORT] == ["2025-01-01", "2025-04-01", "2025-07-01", "2025-10-01"]


def test_precision_and_recall_of_a_warning_list():
    assert c.precision_at([9, 8, 7, 6], [True, False, True, False], 2) == (0.5, 0.5)


def test_ties_at_the_edge_are_shared_evenly():
    # one clear warning, then two packages tied for the second place, one of them abandoned
    assert c.precision_at([9, 5, 5], [True, True, False], 2) == (0.75, 0.75)


def test_average_precision_of_a_perfect_and_an_uninformative_ranking():
    assert c.average_precision([3, 2, 1, 0], [True, True, False, False]) == 1.0
    assert c.average_precision([1, 1, 1, 1], [True, False, False, False]) == 0.25


def test_health_matches_the_model_rule():
    w = c.v1_weights()
    r = row(False, pct_maintainer_activity=60.0, pct_release_recency=30.0)
    assert c.health(r, w) == pytest.approx((60 * 20 + 30 * 10) / 30)
    with_deps = {**r, "graph_terms_included": True, "dependency_risk": 40.0}
    assert c.health(with_deps, w) == pytest.approx((60 * 20 + 30 * 10 + 60 * 15) / 45)
    with_advisory = {**r, "open_advisories": 2}
    assert c.health(with_advisory, w) == pytest.approx((60 * 20 + 30 * 10) / 35)


def test_an_unscored_package_is_never_warned_on():
    assert c.faultline_risk(c.v1_weights())(row(True, score=None)) == c.NEVER


def test_the_stars_row_is_left_out_until_there_are_star_counts():
    rows = [
        row(
            i == 0,
            package=f"p{i}",
            repo=f"o/p{i}",
            event=None,
            stars=None,
            commit_days=i,
            release_recency_days=i,
            label="healthy",
        )
        for i in range(25)
    ]
    result = c.report({c.REPORT[0]: rows}, c.v1_weights(), resamples=20)
    assert (
        "Fewest stars (today's count)" not in result["mean"]
        and "Time since last commit" in result["mean"]
    )


def test_tuning_never_does_worse_than_v1_on_the_training_data():
    rows = [
        row(i < 4, pct_maintainer_activity=float(i * 7 % 100), pct_release_recency=float(i * 3))
        for i in range(30)
    ]
    tuned = c.tune([rows], tries=40)

    def fit(w):
        return c.average_precision(
            [c.faultline_risk(w)(r) for r in rows], [r["abandoned"] for r in rows]
        )

    assert fit(tuned) >= fit(c.v1_weights())


def test_the_day_a_package_counts_as_abandoned():
    cut = date(2025, 1, 1)
    archived, inactive = date(2025, 3, 2), date(2025, 6, 7)
    assert c.abandoned_on("abandoned_archived", cut, archived, None, []) == archived
    assert c.abandoned_on("abandoned_inactive", cut, None, inactive, []) == inactive
    # last commit 100 days ago, last release 300 days ago: the commit is the last sign of life
    silent = c.abandoned_on("abandoned_silent", cut, None, None, [100, 300])
    assert silent == cut + timedelta(days=265)
    assert c.abandoned_on("abandoned_silent", cut, None, None, [None, None]) is None
    assert c.abandoned_on("healthy", cut, None, None, [10, 10]) is None


def test_lead_time_counts_from_the_first_correct_warning():
    def rows(risky):
        out = [row(False, package=f"p{i}", event=None, risk=0) for i in range(20)]
        out[0] = row(True, package=risky, event=date(2025, 10, 1), risk=9)
        return out

    by_cutoff = {date(2025, 4, 1): rows("same"), date(2025, 1, 1): rows("same")}
    result = c.lead_time(by_cutoff, lambda r: r["risk"])
    assert result["packages"] == 1
    assert result["median_months"] == pytest.approx(273 / 30.44)


def test_scorecard_is_compared_only_on_the_packages_it_scanned():
    rows = [
        row(i == 0, stars=1, commit_days=i, release_recency_days=i, scorecard=float(i))
        for i in range(10)
    ] + [
        row(True, stars=1, commit_days=1, release_recency_days=1, scorecard=None) for _ in range(10)
    ]
    result = c.scorecard_comparison({c.REPORT[0]: rows}, c.v1_weights())
    assert result["coverage"] == 0.5 and result["base_rate"] == 0.1
    assert result["mean"]["OpenSSF Scorecard"]["precision"] == 1.0
    unscanned = [{**r, "scorecard": None} for r in rows]
    assert c.scorecard_comparison({c.REPORT[0]: unscanned}, c.v1_weights()) is None


def test_recommended_packages_are_compared_with_everyone():
    good = row(False, score=75.0)
    assert c.recommended(good)
    for worse in (
        {"score": 59.9},
        {"score": None},
        {"status": "dormant"},
        {"release_recency_days": 731},
        {"open_advisories": 1},
    ):
        assert not c.recommended({**good, **worse})
    rows = [good, good, row(True, score=10.0), row(True, score=20.0)]
    assert c.recommendation_check({c.REPORT[0]: rows}) == {
        "recommended": 2,
        "recommended_abandoned": 0.0,
        "all": 4,
        "all_abandoned": 0.5,
    }


def test_intervals_separate_a_useful_signal_from_a_useless_one():
    rows = [
        {"repo": f"o/{i}", "abandoned": i < 30, "good": 100 - i, "useless": 0} for i in range(400)
    ]
    named = {c.V1: lambda r: r["good"], "coin": lambda r: r["useless"]}
    out = c.uncertainty({c.REPORT[0]: rows}, named, resamples=200)
    assert c.verdict(*out["coin"]["v1_minus_precision"]) == "Faultline is better"
    same = c.uncertainty({c.REPORT[0]: rows}, {c.V1: named["coin"], "twin": named["coin"]}, 100)
    assert c.verdict(*same["twin"]["v1_minus_precision"]) == "too close to call"


def test_verdict_needs_the_whole_interval_on_one_side():
    assert c.verdict(0.01, 0.2) == "Faultline is better"
    assert c.verdict(-0.2, -0.01) == "Faultline is worse"
    assert c.verdict(-0.01, 0.2) == "too close to call"


def test_alive_means_activity_in_the_last_90_days():
    assert c.alive({"commit_days": 10, "release_recency_days": 900})
    assert c.alive({"commit_days": None, "release_recency_days": 90})
    assert not c.alive({"commit_days": 120, "release_recency_days": 400})
    assert not c.alive({"commit_days": None, "release_recency_days": None})


def test_stress_tests_remove_the_packages_the_label_gives_away():
    def make(i, label, quiet):
        days = 400 if quiet else 10
        return row(
            label != "healthy",
            package=f"p{i}",
            repo=f"o/p{i}",
            label=label,
            commit_days=days,
            release_recency_days=days,
            stars=None,
            event=None,
        )

    rows = (
        [make(i, "abandoned_silent", True) for i in range(10)]  # quiet already, then silent
        + [make(100 + i, "healthy", True) for i in range(10)]
        + [make(200, "abandoned_archived", False)]
        + [make(300 + i, "healthy", False) for i in range(30)]
    )
    out = c.stress_tests({c.REPORT[0]: rows}, c.v1_weights())
    assert out["looked_alive"]["abandoned"] == 1  # only the archived one was still alive
    assert out["by_outcome"]["Archived on GitHub"]["abandoned"] == 1
    assert out["by_outcome"]["Marked Inactive on PyPI"] is None  # none to measure
    assert "Stress tests" in "\n".join(c.stress_markdown(out))
