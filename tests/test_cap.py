"""④ 封顶：正好达到、已超过、封顶为 0。"""

from __future__ import annotations

import pytest

from commcalc.engine import compute_commission
from tests.cases import CAP_CASES
from tests.support import assert_case

IDS = [case["id"] for case in CAP_CASES]


@pytest.mark.parametrize("case", CAP_CASES, ids=IDS)
def test_cap(case: dict) -> None:
    assert_case(case)


def test_cap_case_count_matches_matrix() -> None:
    assert len(CAP_CASES) == len({case["id"] for case in CAP_CASES}) == 9


def test_cap_never_raises_zero_commission_to_cap() -> None:
    """封顶是上限不是保底：提成为 0 时不会被抬到封顶值。"""

    result = compute_commission(1, tiers=[{"start_cents": 0, "rate_bp": 500}], cap_cents=500)
    assert result.rounded_cents == 0
    assert result.payable_cents == 0
    assert result.cap_applied is False


def test_cap_zero_blocks_everything() -> None:
    """封顶为 0 时无论金额多大都计提 0。"""

    for gross in (0, 1, 50_000, 1_000_000):
        result = compute_commission(gross, tiers=[{"start_cents": 0, "rate_bp": 1000}], cap_cents=0)
        assert result.payable_cents == 0
