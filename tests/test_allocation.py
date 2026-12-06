"""③ 分配尾差：1 分钱分给 3 人、负数扣回、权重含 0。"""

from __future__ import annotations

import pytest

from commcalc.engine import allocate, allocate_equal
from tests.cases import ALLOCATION_CASES
from tests.support import assert_case

IDS = [case["id"] for case in ALLOCATION_CASES]


@pytest.mark.parametrize("case", ALLOCATION_CASES, ids=IDS)
def test_allocation(case: dict) -> None:
    assert_case(case)


def test_allocation_case_count_matches_matrix() -> None:
    assert len(ALLOCATION_CASES) == len({case["id"] for case in ALLOCATION_CASES}) == 15


def test_one_cent_to_three_people_never_invents_money() -> None:
    """1 分分给 3 人：只能有一个人拿到 1 分，合计严格等于 1。"""

    parts = allocate(1, [1, 1, 1])
    assert parts == [1, 0, 0]
    assert sum(parts) == 1
    assert allocate(-1, [1, 1, 1]) == [-1, 0, 0]


def test_equal_allocation_is_deterministic() -> None:
    """同一输入重复调用结果一致；尾差永远落在序号靠前的人身上。"""

    assert allocate_equal(10, 3) == [4, 3, 3]
    assert allocate_equal(10, 3) == allocate_equal(10, 3)
    assert allocate_equal(-10, 3) == [-4, -3, -3]
