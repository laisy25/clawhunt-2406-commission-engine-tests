"""引擎底层函数的单元测试：覆盖引擎里不被矩阵直接触达的分支。"""

from __future__ import annotations

from fractions import Fraction

import pytest

from commcalc.engine import (
    BASIS_POINTS,
    CommissionError,
    EmptyTierError,
    NegativeAmountError,
    Tier,
    TierOrderError,
    allocate,
    allocate_equal,
    brute_force_commission,
    compute_commission,
    compute_per_segment_rounded,
    half_up,
    normalize_tiers,
    rate_at,
)

TIERS = (
    Tier(0, 500),
    Tier(10_000, 800),
    Tier(50_000, 1000),
)


def test_basis_points_is_ten_thousand() -> None:
    assert BASIS_POINTS == 10_000


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (Fraction(0), 0),
        (Fraction(1, 2), 1),
        (Fraction(49, 100), 0),
        (Fraction(3, 2), 2),
        (Fraction(9999, 10000), 1),
        (Fraction(10), 10),
    ],
    ids=["零", "半分进位", "0.49", "1.5", "0.9999", "整数"],
)
def test_half_up(value: Fraction, expected: int) -> None:
    assert half_up(value) == expected


def test_half_up_rejects_negative() -> None:
    with pytest.raises(NegativeAmountError):
        half_up(Fraction(-1, 2))


@pytest.mark.parametrize(
    ("position", "expected"),
    [(0, 500), (1, 500), (9_999, 500), (10_000, 800), (49_999, 800), (50_000, 1000), (10**9, 1000)],
    ids=["起点", "第二分", "档位前一分", "第二档起点", "第三档前一分", "第三档起点", "超大额"],
)
def test_rate_at(position: int, expected: int) -> None:
    assert rate_at(position, TIERS) == expected


def test_rate_at_rejects_negative_position() -> None:
    with pytest.raises(NegativeAmountError):
        rate_at(-1, TIERS)


def test_normalize_tiers_accepts_tier_and_mapping() -> None:
    mixed = normalize_tiers([Tier(0, 500), {"start_cents": 1000, "rate_bp": 900}])
    assert mixed == (Tier(0, 500), Tier(1000, 900))


def test_normalize_tiers_rejects_none_and_empty() -> None:
    with pytest.raises(EmptyTierError):
        normalize_tiers(None)
    with pytest.raises(EmptyTierError):
        normalize_tiers([])


@pytest.mark.parametrize(
    ("tiers", "error_type"),
    [
        ([{"start_cents": 0}], CommissionError),
        (["oops"], CommissionError),
        (42, CommissionError),
        ([{"start_cents": 5, "rate_bp": 500}], TierOrderError),
        ([{"start_cents": 0, "rate_bp": 500}, {"start_cents": 0, "rate_bp": 600}], TierOrderError),
        ([{"start_cents": 0, "rate_bp": -5}], CommissionError),
        ([{"start_cents": 0, "rate_bp": 10_001}], CommissionError),
        ([{"start_cents": 0, "rate_bp": 500.0}], CommissionError),
    ],
    ids=["缺字段", "非字典", "不可迭代", "首档非零", "起点重复", "负费率", "费率超限", "小数费率"],
)
def test_normalize_tiers_rejections(tiers: object, error_type: type) -> None:
    with pytest.raises(error_type):
        normalize_tiers(tiers)  # type: ignore[arg-type]


def test_brute_force_handles_zero_and_negative() -> None:
    assert brute_force_commission(0, TIERS) == 0
    with pytest.raises(NegativeAmountError):
        brute_force_commission(-1, TIERS)


def test_brute_force_matches_engine_on_known_amount() -> None:
    assert brute_force_commission(20_000, TIERS) == 1300


def test_per_segment_rounding_respects_cap() -> None:
    """逐段取整口径同样受封顶约束（对照口径不能突破封顶）。"""

    value = compute_per_segment_rounded(
        3, tiers=[{"start_cents": 0, "rate_bp": 5000}], cap_cents=1
    )
    assert value == 1


def test_allocate_equal_one_cent_three_people() -> None:
    assert allocate_equal(1, 3) == [1, 0, 0]
    assert allocate_equal(-1, 3) == [-1, 0, 0]
    assert sum(allocate_equal(1000, 7)) == 1000


def test_allocate_rejects_bad_inputs() -> None:
    with pytest.raises(CommissionError):
        allocate(100, None)  # type: ignore[arg-type]
    with pytest.raises(CommissionError):
        allocate(100, 5)  # type: ignore[arg-type]
    with pytest.raises(CommissionError):
        allocate(100, [])
    with pytest.raises(CommissionError):
        allocate(100, [0, 0])
    with pytest.raises(CommissionError):
        allocate(100, [1, -2])
    with pytest.raises(CommissionError):
        allocate(100, [1, 1.5])  # type: ignore[list-item]
    with pytest.raises(CommissionError):
        allocate_equal(100, 0)
    with pytest.raises(CommissionError):
        allocate_equal(100, -1)


def test_compute_rejects_non_int_amounts() -> None:
    with pytest.raises(CommissionError):
        compute_commission(True, tiers=TIERS)  # type: ignore[arg-type]
    with pytest.raises(CommissionError):
        compute_commission(100, tiers=TIERS, discount_cents="1")  # type: ignore[arg-type]


def test_result_exposes_cap_flag() -> None:
    capped = compute_commission(20_000, tiers=TIERS, cap_cents=100)
    assert capped.cap_applied is True
    assert capped.payable_cents == 100
    uncapped = compute_commission(20_000, tiers=TIERS)
    assert uncapped.cap_applied is False


def test_engine_under_test_exposes_swap_seam() -> None:
    """换客户引擎时只改 tests/engine_under_test.py，四个入口必须齐全。"""

    from tests import engine_under_test

    for name in (
        "compute_commission",
        "compute_per_segment_rounded",
        "allocate",
        "allocate_equal",
    ):
        assert callable(getattr(engine_under_test, name)), f"适配层缺 {name}"
