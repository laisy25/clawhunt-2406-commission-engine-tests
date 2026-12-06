"""用例执行与断言的小工具：让矩阵里的每条用例都能被单独跑、单独报告。"""

from __future__ import annotations

from fractions import Fraction
from typing import Any

from commcalc.engine import (
    CommissionError,
    EmptyTierError,
    NegativeAmountError,
    Tier,
    TierOrderError,
    normalize_tiers,
)
from tests.engine_under_test import (
    allocate,
    allocate_equal,
    compute_commission,
    compute_per_segment_rounded,
)

ERRORS: dict[str, type[BaseException]] = {
    "CommissionError": CommissionError,
    "NegativeAmountError": NegativeAmountError,
    "EmptyTierError": EmptyTierError,
    "TierOrderError": TierOrderError,
}


def resolve_inputs(inputs: dict[str, Any]) -> dict[str, Any]:
    """把矩阵里的字符串占位替换成真实 Tier 对象（避免矩阵 import 引擎类型）。"""

    resolved = dict(inputs)
    tiers = resolved.get("tiers")
    if isinstance(tiers, list):
        resolved["tiers"] = [
            Tier(0, 500) if item == "TIER_0_500" else item for item in tiers
        ]
    return resolved


def run_case(case: dict[str, Any]) -> Any:
    """按用例类型执行：分配用例走 allocate / allocate_equal，其余走计算引擎。"""

    inputs = resolve_inputs(case["inputs"])
    if "weights" in inputs:
        return allocate(inputs["total_cents"], inputs["weights"])
    if "people" in inputs:
        return allocate_equal(inputs["total_cents"], inputs["people"])
    return compute_commission(**inputs)


def assert_case(case: dict[str, Any]) -> None:
    """逐字段核对期望；期望里写什么就断言什么，没写的不猜。"""

    expect = case["expect"]
    error_name = expect.get("error")
    if error_name is not None:
        raise_expected(case, ERRORS[error_name])
        return

    if "parts" in expect:
        parts = run_case(case)
        assert parts == expect["parts"], f"{case['id']} 分配结果不符：{parts} != {expect['parts']}"
        assert sum(parts) == resolve_inputs(case["inputs"])["total_cents"], (
            f"{case['id']} 分配后合计不等于待分配金额：{sum(parts)}"
        )
        return

    result = run_case(case)
    for key, value in expect.items():
        if key == "error":
            continue
        if key == "exact":
            assert result.exact_cents == Fraction(*value), (
                f"{case['id']} 精确值不符：{result.exact_cents} != {Fraction(*value)}"
            )
        elif key == "segments":
            actual = [(segment.amount_cents, segment.rate_bp) for segment in result.segments]
            assert actual == [tuple(item) for item in value], (
                f"{case['id']} 分段不符：{actual} != {value}"
            )
        elif key == "per_segment_rounded":
            actual = compute_per_segment_rounded(**resolve_inputs(case["inputs"]))
            assert actual == value, f"{case['id']} 逐段取整对照值不符：{actual} != {value}"
        else:
            actual = getattr(result, key)
            assert actual == value, f"{case['id']} {key} 不符：{actual} != {value}"


def raise_expected(case: dict[str, Any], error_type: type[BaseException]) -> None:
    import pytest

    with pytest.raises(error_type):
        run_case(case)


def describe_case(case: dict[str, Any]) -> str:
    """把用例渲染成一行可读输入，用于断言失败的提示与测试清单。"""

    inputs = case["inputs"]
    if "weights" in inputs:
        return f"total={inputs['total_cents']}, weights={inputs['weights']}"
    if "people" in inputs:
        return f"total={inputs['total_cents']}, people={inputs['people']}"
    parts = [f"gross={inputs['gross_cents']}"]
    if "discount_cents" in inputs:
        parts.append(f"discount={inputs['discount_cents']}")
    if "deposit_cents" in inputs:
        parts.append(f"deposit={inputs['deposit_cents']}")
    if "cap_cents" in inputs:
        parts.append(f"cap={inputs['cap_cents']}")
    tiers = inputs.get("tiers")
    if isinstance(tiers, list) and tiers:
        rendered = []
        for item in tiers:
            if isinstance(item, dict):
                rendered.append(f"({item.get('start_cents', '缺')},{item.get('rate_bp', '缺')})")
            else:
                rendered.append("(0,500)" if item == "TIER_0_500" else repr(item))
        parts.append("tiers=[" + ", ".join(rendered) + "]")
    elif isinstance(tiers, list):
        parts.append("tiers=[]")
    else:
        parts.append(f"tiers={tiers!r}")
    return ", ".join(parts)


def describe_expect(case: dict[str, Any]) -> str:
    """把期望渲染成一行可读结论。"""

    expect = case["expect"]
    if "error" in expect:
        return "抛 " + expect["error"]
    if "parts" in expect:
        return "分配 " + "/".join(str(value) for value in expect["parts"])
    chunks = []
    for key in ("net_cents", "exact", "rounded_cents", "payable_cents", "cap_applied", "segments", "per_segment_rounded"):
        if key not in expect:
            continue
        value = expect[key]
        if key == "exact":
            chunks.append(f"精确 {value[0]}/{value[1]} 分")
        elif key == "segments":
            chunks.append("分段 " + "+".join(f"{amount}@{rate}bp" for amount, rate in value))
        elif key == "cap_applied":
            chunks.append("封顶生效 " + ("是" if value else "否"))
        elif key == "per_segment_rounded":
            chunks.append(f"逐段取整口径 {value} 分")
        else:
            chunks.append(f"{key} {value}")
    return "；".join(chunks) if chunks else "（仅校验不报错）"


def tiers_of(case: dict[str, Any]) -> Any:
    """给测试清单用：直接暴露规范化后的档位，便于核对。"""

    tiers = case["inputs"].get("tiers")
    if isinstance(tiers, list) and tiers:
        return normalize_tiers([Tier(0, 500) if item == "TIER_0_500" else item for item in tiers])
    return None
