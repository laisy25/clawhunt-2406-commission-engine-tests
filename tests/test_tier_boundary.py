"""① 阶梯临界：档位起点、差 1 分、单笔跨 3 档。"""

from __future__ import annotations

import pytest

from tests.cases import TIER_CASES
from tests.support import assert_case, describe_case

IDS = [case["id"] for case in TIER_CASES]


@pytest.mark.parametrize("case", TIER_CASES, ids=IDS)
def test_tier_boundary(case: dict) -> None:
    assert_case(case)


def test_tier_case_count_matches_matrix() -> None:
    """清单里的用例条数与矩阵一致，防止加了用例却忘了出现在清单里。"""

    assert len(TIER_CASES) == len({case["id"] for case in TIER_CASES}) == 12


def test_boundary_one_cent_changes_marginal_rate() -> None:
    """差 1 分跨档：多出那一分按新档费率计提，而不是整笔换档。"""

    from commcalc.engine import compute_commission

    cases = {case["id"]: case for case in TIER_CASES}
    below = compute_commission(10_000, tiers=cases["T03"]["inputs"]["tiers"])
    above = compute_commission(10_001, tiers=cases["T03"]["inputs"]["tiers"])
    from fractions import Fraction

    assert above.exact_cents - below.exact_cents == Fraction(8, 100)


def test_describe_case_is_readable() -> None:
    """用例渲染函数能给出输入摘要（测试清单复用同一函数，避免两份口径）。"""

    text = describe_case(TIER_CASES[0])
    assert "gross=10000" in text and "tiers=[" in text
