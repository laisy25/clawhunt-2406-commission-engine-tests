"""⑥ 零与异常：基数 0、全部押金、负数输入、空阶梯数组。"""

from __future__ import annotations

import pytest

from commcalc.engine import (
    CommissionError,
    EmptyTierError,
    NegativeAmountError,
    TierOrderError,
    compute_commission,
)
from tests.cases import EDGE_CASES
from tests.support import assert_case

IDS = [case["id"] for case in EDGE_CASES]


@pytest.mark.parametrize("case", EDGE_CASES, ids=IDS)
def test_edge_and_errors(case: dict) -> None:
    assert_case(case)


def test_edge_case_count_matches_matrix() -> None:
    assert len(EDGE_CASES) == len({case["id"] for case in EDGE_CASES}) == 18


@pytest.mark.parametrize(
    ("gross", "discount", "deposit", "error_type"),
    [
        (0, 1, 0, CommissionError),
        (0, 0, 1, CommissionError),
        (1, 1, 1, CommissionError),
        (-1, 0, 0, NegativeAmountError),
        (100, -5, 0, NegativeAmountError),
    ],
    ids=["零金额扣折扣", "零金额扣押金", "超额叠加", "负回款", "负折扣"],
)
def test_net_amount_never_goes_negative(gross: int, discount: int, deposit: int, error_type: type) -> None:
    with pytest.raises(error_type):
        compute_commission(
            gross,
            tiers=[{"start_cents": 0, "rate_bp": 500}],
            discount_cents=discount,
            deposit_cents=deposit,
        )


def test_zero_base_has_no_segments() -> None:
    result = compute_commission(0, tiers=[{"start_cents": 0, "rate_bp": 500}])
    assert result.net_cents == 0
    assert result.segments == ()
    assert result.payable_cents == 0


def test_error_types_are_distinguishable() -> None:
    """空档位、顺序错、负金额是三类不同的异常，便于上层分别处理。"""

    assert issubclass(EmptyTierError, CommissionError)
    assert issubclass(TierOrderError, CommissionError)
    assert issubclass(NegativeAmountError, CommissionError)
    with pytest.raises(EmptyTierError):
        compute_commission(100, tiers=[])
    with pytest.raises(TierOrderError):
        compute_commission(100, tiers=[{"start_cents": 10, "rate_bp": 500}])
    with pytest.raises(NegativeAmountError):
        compute_commission(-100, tiers=[{"start_cents": 0, "rate_bp": 500}])
