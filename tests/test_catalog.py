"""测试清单与用例矩阵的一致性校验（防止清单过期）。"""

from __future__ import annotations

from pathlib import Path

from tests.cases import ALL_CASES
from tests.support import describe_case, describe_expect
from tools.gen_catalog import CATALOG_PATH, render_catalog


def test_catalog_is_up_to_date() -> None:
    assert CATALOG_PATH.exists(), "缺 docs/test-catalog.md，先跑 python tools/gen_catalog.py"
    assert CATALOG_PATH.read_text(encoding="utf-8") == render_catalog()


def test_every_case_is_listed_with_input_and_expectation() -> None:
    """清单必须逐条列出每个用例的输入与期望输出。"""

    text = render_catalog()
    for case in ALL_CASES:
        row = f"| {case['id']} | {case['title']} | `{describe_case(case)}` | {describe_expect(case)} |"
        assert row in text, f"{case['id']} 未按「输入/期望」完整出现在清单里"


def test_case_ids_are_unique_and_counts_meet_acceptance() -> None:
    """验收要求 ≥40 条参数化用例；这里同时防止编号重复导致测试互相覆盖。"""

    ids = [case["id"] for case in ALL_CASES]
    assert len(ids) == len(set(ids))
    assert len(ids) >= 40
