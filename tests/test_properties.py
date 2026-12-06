"""⑦ 四条属性测试（hypothesis）。

P1 分配守恒：任意合法输入下，每人金额之和等于可计提金额；
P2 确定性：同一输入重复计算结果完全相同；
P3 单调性：折扣与封顶固定时，增加回款金额提成不减少；
P4 暴力一致：金额 ≤100000 分时，跨档结果与逐分累加的暴力算法一致。
"""

from __future__ import annotations

from fractions import Fraction

from hypothesis import HealthCheck, given, settings, strategies as st

from commcalc.engine import BASIS_POINTS, brute_force_commission, half_up
from tests.engine_under_test import allocate, compute_commission

POSITIVE_AMOUNT = st.integers(min_value=0, max_value=1_000_000)
WEIGHTS = st.lists(
    st.integers(min_value=0, max_value=100), min_size=1, max_size=6
).filter(lambda weights: sum(weights) > 0)

T3 = [
    {"start_cents": 0, "rate_bp": 500},
    {"start_cents": 10_000, "rate_bp": 800},
    {"start_cents": 50_000, "rate_bp": 1000},
]


def _marginal_rate(position_cents: int, tiers: list[dict[str, int]]) -> int:
    """测试侧独立实现的边际费率：逐分判断落在哪一档（不复用引擎的分段逻辑）。"""

    rate_bp = tiers[0]["rate_bp"]
    for tier in tiers:
        if position_cents >= tier["start_cents"]:
            rate_bp = tier["rate_bp"]
        else:
            break
    return rate_bp


@st.composite
def tier_arrays(draw):
    """随机阶梯：起点严格递增、第一档为 0，费率任意（可高可低、可为 0）。"""

    starts = sorted(draw(st.lists(st.integers(1, 100_000), min_size=0, max_size=4, unique=True)))
    rates = draw(st.lists(st.integers(0, BASIS_POINTS), min_size=len(starts) + 1, max_size=len(starts) + 1))
    tiers = [{"start_cents": 0, "rate_bp": rates[0]}]
    tiers.extend(
        {"start_cents": start, "rate_bp": rate} for start, rate in zip(starts, rates[1:])
    )
    return tiers


@given(total=st.integers(min_value=-1_000_000, max_value=1_000_000), weights=WEIGHTS)
@settings(max_examples=200, deadline=None)
def test_allocation_parts_sum_to_total(total: int, weights: list[int]) -> None:
    """P1：分配后每人金额之和恒等于可计提金额（负数扣回同样守恒）。"""

    parts = allocate(total, weights)
    assert len(parts) == len(weights)
    assert sum(parts) == total
    if total > 0:
        assert all(part >= 0 for part in parts)
    elif total < 0:
        assert all(part <= 0 for part in parts)


@given(
    gross=POSITIVE_AMOUNT,
    discount=st.integers(min_value=0, max_value=3000),
    cap=st.one_of(st.none(), st.integers(min_value=0, max_value=5000)),
    tiers=tier_arrays(),
)
@settings(max_examples=150, deadline=None)
def test_repeated_calculation_is_identical(gross: int, discount: int, cap: int | None, tiers: list) -> None:
    """P2：同一输入重复计算结果相同（字段级完全一致，含精确分数与分段）。"""

    discount = min(discount, gross)
    first = compute_commission(gross, tiers=tiers, discount_cents=discount, cap_cents=cap)
    second = compute_commission(gross, tiers=tiers, discount_cents=discount, cap_cents=cap)
    assert first == second
    assert first.exact_cents == second.exact_cents
    assert first.payable_cents == second.payable_cents
    assert first.segments == second.segments


@given(
    gross=st.integers(min_value=0, max_value=200_000),
    extra=st.integers(min_value=0, max_value=200_000),
    discount=st.integers(min_value=0, max_value=3000),
    cap=st.integers(min_value=0, max_value=5000),
)
@settings(max_examples=200, deadline=None)
def test_more_receipts_never_lowers_commission(gross: int, extra: int, discount: int, cap: int) -> None:
    """P3：折扣与封顶固定时，回款增加提成不减少（不出现倒挂）。"""

    discount = min(discount, gross)
    low = compute_commission(gross, tiers=T3, discount_cents=discount, cap_cents=cap)
    high = compute_commission(gross + extra, tiers=T3, discount_cents=discount, cap_cents=cap)
    assert high.payable_cents >= low.payable_cents
    assert high.exact_cents >= low.exact_cents


@given(net=st.integers(min_value=0, max_value=100_000), tiers=tier_arrays())
@settings(
    max_examples=60,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
def test_cross_tier_matches_brute_force(net: int, tiers: list) -> None:
    """P4：≤100000 分时，分段累进结果与逐分累加的暴力算法一致。"""

    engine_result = compute_commission(net, tiers=tiers)
    total_bp = sum(_marginal_rate(position, tiers) for position in range(net))
    expected_exact = Fraction(total_bp, BASIS_POINTS)

    # ① 精确值与逐分累加完全一致（不只是取整后相等）
    assert engine_result.exact_cents == expected_exact
    # ② 取整结果与引擎自己的 half-up 一致
    assert engine_result.payable_cents == half_up(expected_exact)
    # ③ 与暴力参考实现一致
    assert brute_force_commission(net, tiers) == engine_result.payable_cents
