from super_ev.oddsmath import (
    american_to_decimal, decimal_to_american, american_to_implied_prob,
    to_decimal, devig_two_way, ev_percent, kelly_fraction,
)


def test_american_decimal_roundtrip():
    assert american_to_decimal(150) == 2.5
    assert round(american_to_decimal(-200), 4) == 1.5
    assert round(decimal_to_american(2.5)) == 150
    assert round(decimal_to_american(1.5)) == -200


def test_implied_prob():
    assert round(american_to_implied_prob(110), 4) == round(100 / 210, 4)
    assert round(american_to_implied_prob(-130), 4) == round(130 / 230, 4)


def test_to_decimal_coercion():
    assert to_decimal(2.1) == 2.1          # already decimal
    assert to_decimal(150) == 2.5          # american positive
    assert round(to_decimal(-200), 2) == 1.5  # american negative
    assert to_decimal(0.5) is None         # invalid
    assert to_decimal(None) is None


def test_devig_sums_to_one():
    a, b = devig_two_way(0.55, 0.50)
    assert round(a + b, 9) == 1.0


def test_ev_and_kelly_signs():
    # 55% true prob at even money (+100 -> decimal 2.0) is strongly +EV.
    assert ev_percent(0.55, 2.0) > 0
    assert kelly_fraction(0.55, 2.0) > 0
    # 40% true prob at even money is -EV; kelly clamps to 0.
    assert ev_percent(0.40, 2.0) < 0
    assert kelly_fraction(0.40, 2.0) == 0.0
