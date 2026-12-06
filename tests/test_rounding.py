"""② 取整：单段 0.5 分、多段只在末尾取整一次。"""

from __future__ import annotations

import pytest

from commcalc.engine import compute_commission, compute_per_segment_rounded
from tests.cases import ROUNDING_CASES
from tests.support import assert_case

IDS = [case["id"] for case in ROUNDING_CASES]


@pytest.mark.parametrize("case", ROUNDING_CASES, ids=IDS)
def test_rounding(case: dict) -> None:
    assert_case(case)


def test_rounding_case_count_matches_matrix() -> None:
    assert len(ROUNDING_CASES) == len({case["id"] for case in ROUNDING_CASES}) == 10


@pytest.mark.parametrize(
    "case_id",
    ["R04", "R05", "R10"],
    ids=["两段各半分", "三段各四分", "三段各半分"],
)
def test_per_segment_rounding_differs_from_engine(case_id: str) -> None:
    """逐段取整与末尾一次取整在这些用例上必须给出不同结果，否则对比无意义。"""

    case = next(item for item in ROUNDING_CASES if item["id"] == case_id)
    inputs = case["inputs"]
    engine_value = compute_commission(**inputs).payable_cents
    per_segment_value = compute_per_segment_rounded(**inputs)
    assert engine_value == case["expect"]["payable_cents"]
    assert per_segment_value == case["expect"]["per_segment_rounded"]
    assert engine_value != per_segment_value


def test_exact_half_cent_rounds_up_once() -> None:
    """0.5 分进 1 分、1.5 分进 2 分：half-up 而不是银行家舍入。"""

    tiers = [{"start_cents": 0, "rate_bp": 5000}]
    assert compute_commission(1, tiers=tiers).payable_cents == 1
    assert compute_commission(3, tiers=tiers).payable_cents == 2
    assert compute_commission(5, tiers=tiers).payable_cents == 3
