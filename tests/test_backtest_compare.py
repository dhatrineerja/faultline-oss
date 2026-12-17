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
        row(i == 0, stars=None, commit_days=i, release_recency_days=i, label="healthy")
        for i in range(25)
    ]
    result = c.report({c.REPORT[0]: rows}, c.v1_weights())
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
