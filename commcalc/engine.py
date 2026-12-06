"""提成计算引擎核心。

口径约定（与「提成规则表」数据契约一致）：

* 金额一律用整数「分」，费率一律用整数「万分比」(basis points, bp)，全程不出现浮点数；
* 阶梯是累进式（marginal）：每档只对落入 ``[start, 下一档 start)`` 区间的金额计提；
* 精确值用 :class:`fractions.Fraction` 承载，**只在末尾一次性**四舍五入（half-up）到分；
* 押金不计提；折扣在计提前从回款金额中扣除，两者都不进计提基数；
* 封顶对取整后的提成生效，``cap_cents=0`` 表示本期一律不计提。

金额分配（把一个人的提成拆给多人、或负数扣回）单独由 :func:`allocate` 处理，
采用「按权重取整 + 余数按小数部分从大到小、同余数按序号先后」的确定性规则，
保证子项之和恒等于待分配金额。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
from typing import Iterable, Mapping, Sequence

BASIS_POINTS = 10_000
"""万分比基数：费率 500 表示 5.00%。"""


class CommissionError(ValueError):
    """提成输入不合法（金额、费率、档位结构）。"""


class NegativeAmountError(CommissionError):
    """出现负金额或负权重。"""


class EmptyTierError(CommissionError):
    """阶梯数组为空。"""


class TierOrderError(CommissionError):
    """档位起点缺失、为负或不严格递增。"""


@dataclass(frozen=True, slots=True)
class Tier:
    """一个累进档位。

    :param start_cents: 该档累计起点的金额（含），第一档必须为 0。
    :param rate_bp: 该档费率，万分比。
    """

    start_cents: int
    rate_bp: int


@dataclass(frozen=True, slots=True)
class Segment:
    """本次计提中真正落入某一档的金额段。"""

    tier_index: int
    start_cents: int
    end_cents: int
    amount_cents: int
    rate_bp: int
    exact_cents: Fraction


@dataclass(frozen=True, slots=True)
class CommissionResult:
    """一次计提的完整结果，便于测试逐字段断言。"""

    gross_cents: int
    discount_cents: int
    deposit_cents: int
    net_cents: int
    exact_cents: Fraction
    rounded_cents: int
    cap_cents: int | None
    payable_cents: int
    segments: tuple[Segment, ...] = field(default_factory=tuple)

    @property
    def cap_applied(self) -> bool:
        """封顶是否真的削掉了一部分提成（正好等于封顶时返回 False）。"""

        return self.cap_cents is not None and self.rounded_cents > self.cap_cents


def _require_int(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise CommissionError(f"{label}必须是整数（分或万分比），收到 {value!r}")
    return value


def normalize_tiers(tiers: Iterable[Tier | Mapping[str, int]] | None) -> tuple[Tier, ...]:
    """校验并规范化阶梯数组；支持 :class:`Tier` 与 ``{"start_cents", "rate_bp"}`` 字典。"""

    if tiers is None:
        raise EmptyTierError("阶梯数组不能为空")
    try:
        raw_items = list(tiers)
    except TypeError as exc:  # 传了非可迭代对象
        raise CommissionError("阶梯数组必须是可迭代的档位序列") from exc
    if not raw_items:
        raise EmptyTierError("阶梯数组不能为空")

    normalized: list[Tier] = []
    for index, item in enumerate(raw_items):
        if isinstance(item, Tier):
            start_cents, rate_bp = item.start_cents, item.rate_bp
        elif isinstance(item, Mapping):
            if "start_cents" not in item or "rate_bp" not in item:
                raise CommissionError(f"第 {index + 1} 档缺少 start_cents 或 rate_bp")
            start_cents, rate_bp = item["start_cents"], item["rate_bp"]
        else:
            raise CommissionError(f"第 {index + 1} 档格式不支持：{item!r}")

        _require_int(start_cents, "档位起点")
        _require_int(rate_bp, "费率")
        if start_cents < 0:
            raise TierOrderError("档位起点不能为负")
        if not 0 <= rate_bp <= BASIS_POINTS:
            raise CommissionError(f"费率必须落在 0~{BASIS_POINTS} 万分比之间，收到 {rate_bp}")
        normalized.append(Tier(start_cents, rate_bp))

    if normalized[0].start_cents != 0:
        raise TierOrderError("第一档起点必须为 0")
    for previous, current in zip(normalized, normalized[1:]):
        if current.start_cents <= previous.start_cents:
            raise TierOrderError("档位起点必须严格递增")
    return tuple(normalized)


def _rate_at_normalized(position_cents: int, tiers: tuple[Tier, ...]) -> int:
    rate_bp = tiers[0].rate_bp
    for tier in tiers:
        if position_cents >= tier.start_cents:
            rate_bp = tier.rate_bp
        else:
            break
    return rate_bp


def rate_at(position_cents: int, tiers: Iterable[Tier | Mapping[str, int]]) -> int:
    """返回累计金额推进到 ``position_cents`` 这一分时适用的边际费率（万分比）。"""

    _require_int(position_cents, "金额")
    if position_cents < 0:
        raise NegativeAmountError("金额不能为负")
    return _rate_at_normalized(position_cents, normalize_tiers(tiers))


def half_up(value: Fraction) -> int:
    """四舍五入（half-up）到整数分；负值不允许。"""

    if value < 0:
        raise NegativeAmountError("取整金额不能为负")
    numerator = 2 * value.numerator + value.denominator
    return numerator // (2 * value.denominator)


def _build_segments(net_cents: int, tiers: tuple[Tier, ...]) -> tuple[Segment, ...]:
    segments: list[Segment] = []
    for index, tier in enumerate(tiers):
        if net_cents <= tier.start_cents:
            continue
        upper = tiers[index + 1].start_cents if index + 1 < len(tiers) else None
        end_cents = net_cents if upper is None else min(net_cents, upper)
        amount_cents = end_cents - tier.start_cents
        # 档位起点严格递增，且 net_cents > 该档起点，故 amount_cents 必为正
        segments.append(
            Segment(
                tier_index=index,
                start_cents=tier.start_cents,
                end_cents=end_cents,
                amount_cents=amount_cents,
                rate_bp=tier.rate_bp,
                exact_cents=Fraction(amount_cents * tier.rate_bp, BASIS_POINTS),
            )
        )
    return tuple(segments)


def compute_commission(
    gross_cents: int,
    *,
    tiers: Iterable[Tier | Mapping[str, int]] | None,
    discount_cents: int = 0,
    deposit_cents: int = 0,
    cap_cents: int | None = None,
) -> CommissionResult:
    """计算一笔回款的应计提成。

    :param gross_cents: 回款金额（分），负值非法。
    :param tiers: 累进阶梯数组，第一档起点必须为 0。
    :param discount_cents: 折扣金额（分），计提前扣除。
    :param deposit_cents: 押金金额（分），不计提。
    :param cap_cents: 封顶金额（分），``None`` 表示不封顶，``0`` 表示一律不计提。
    """

    _require_int(gross_cents, "回款金额")
    _require_int(discount_cents, "折扣金额")
    _require_int(deposit_cents, "押金金额")
    if cap_cents is not None:
        _require_int(cap_cents, "封顶金额")

    if gross_cents < 0:
        raise NegativeAmountError("回款金额不能为负")
    if discount_cents < 0:
        raise NegativeAmountError("折扣金额不能为负")
    if deposit_cents < 0:
        raise NegativeAmountError("押金金额不能为负")
    if cap_cents is not None and cap_cents < 0:
        raise CommissionError("封顶金额不能为负")

    normalized = normalize_tiers(tiers)

    if discount_cents + deposit_cents > gross_cents:
        raise CommissionError("折扣与押金之和不能超过回款金额")

    net_cents = gross_cents - discount_cents - deposit_cents
    segments = _build_segments(net_cents, normalized)
    exact_cents = sum((segment.exact_cents for segment in segments), Fraction(0))
    rounded_cents = half_up(exact_cents)
    payable_cents = rounded_cents if cap_cents is None else min(rounded_cents, cap_cents)
    return CommissionResult(
        gross_cents=gross_cents,
        discount_cents=discount_cents,
        deposit_cents=deposit_cents,
        net_cents=net_cents,
        exact_cents=exact_cents,
        rounded_cents=rounded_cents,
        cap_cents=cap_cents,
        payable_cents=payable_cents,
        segments=segments,
    )


def compute_per_segment_rounded(
    gross_cents: int,
    *,
    tiers: Iterable[Tier | Mapping[str, int]] | None,
    discount_cents: int = 0,
    deposit_cents: int = 0,
    cap_cents: int | None = None,
) -> int:
    """对照口径：每段各自取整后再求和（引擎明确不采用，仅用于差异对比）。"""

    result = compute_commission(
        gross_cents,
        tiers=tiers,
        discount_cents=discount_cents,
        deposit_cents=deposit_cents,
        cap_cents=cap_cents,
    )
    total = sum(half_up(segment.exact_cents) for segment in result.segments)
    return total if result.cap_cents is None else min(total, result.cap_cents)


def brute_force_commission(net_cents: int, tiers: Iterable[Tier | Mapping[str, int]]) -> int:
    """暴力参考实现：逐分累加每分的边际费率，最后统一取整。"""

    _require_int(net_cents, "可计提金额")
    if net_cents < 0:
        raise NegativeAmountError("可计提金额不能为负")
    normalized = normalize_tiers(tiers)
    total_bp = 0
    for position in range(net_cents):
        total_bp += _rate_at_normalized(position, normalized)
    return half_up(Fraction(total_bp, BASIS_POINTS))


def allocate(total_cents: int, weights: Sequence[int]) -> list[int]:
    """把 ``total_cents`` 按权重拆成整数份，子项之和恒等于原金额。

    余数按小数部分从大到小分配，同余数按序号先后，结果确定可复现；
    负数 ``total_cents``（扣回）按绝对值同样分配后整体取负。
    """

    _require_int(total_cents, "待分配金额")
    if weights is None:
        raise CommissionError("权重数组不能为空")
    try:
        raw_weights = list(weights)
    except TypeError as exc:
        raise CommissionError("权重数组必须是整数序列") from exc
    if not raw_weights:
        raise CommissionError("权重数组不能为空")

    parsed: list[int] = []
    for weight in raw_weights:
        _require_int(weight, "权重")
        if weight < 0:
            raise CommissionError("权重不能为负")
        parsed.append(weight)

    denominator = sum(parsed)
    if denominator <= 0:
        raise CommissionError("权重之和必须大于 0")

    sign = -1 if total_cents < 0 else 1
    magnitude = abs(total_cents)
    exact_shares = [Fraction(magnitude * weight, denominator) for weight in parsed]
    parts = [share.numerator // share.denominator for share in exact_shares]
    remainder = magnitude - sum(parts)
    order = sorted(
        range(len(parsed)),
        key=lambda index: (parts[index] - exact_shares[index], index),
    )
    for index in order[:remainder]:
        parts[index] += 1
    return [sign * part for part in parts]


def allocate_equal(total_cents: int, people: int) -> list[int]:
    """等权拆给 ``people`` 个人（1 分钱分给 3 人时，第一人拿 1 分）。"""

    _require_int(people, "人数")
    if people <= 0:
        raise CommissionError("人数必须大于 0")
    return allocate(total_cents, [1] * people)
