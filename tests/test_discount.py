"""⑤ 折扣与押金：折扣正好等于档位上限、净额超出全部档位。"""

from __future__ import annotations

import pytest

from commcalc.engine import compute_commission
from tests.cases import DISCOUNT_CASES
from tests.support import assert_case

IDS = [case["id"] for case in DISCOUNT_CASES]


@pytest.mark.parametrize("case", DISCOUNT_CASES, ids=IDS)
def test_discount_and_deposit(case: dict) -> None:
    assert_case(case)


def test_discount_case_count_matches_matrix() -> None:
    assert len(DISCOUNT_CASES) == len({case["id"] for case in DISCOUNT_CASES}) == 14


def test_deposit_is_never_commissionable() -> None:
    """押金全额回款时计提 0；押金减少多少基数，提成就少对应的段。"""

    tiers = [{"start_cents": 0, "rate_bp": 1000}]
    assert compute_commission(15_000, tiers=tiers, deposit_cents=15_000).payable_cents == 0
    assert compute_commission(15_000, tiers=tiers, deposit_cents=5000).net_cents == 10_000


def test_discount_at_tier_upper_bound() -> None:
    """折扣把净额压到档位上限时，正好用满前档，不多不少。"""

    tiers = [
        {"start_cents": 0, "rate_bp": 500},
        {"start_cents": 10_000, "rate_bp": 800},
    ]
    result = compute_commission(20_000, tiers=tiers, discount_cents=10_000)
    assert result.net_cents == 10_000
    assert result.payable_cents == 500
    assert [(segment.amount_cents, segment.rate_bp) for segment in result.segments] == [(10_000, 500)]
