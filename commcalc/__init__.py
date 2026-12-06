"""提成计算引擎（被测模块的公开入口）。"""

from .engine import (
    BASIS_POINTS,
    CommissionError,
    CommissionResult,
    EmptyTierError,
    NegativeAmountError,
    Segment,
    Tier,
    TierOrderError,
    allocate,
    allocate_equal,
    brute_force_commission,
    compute_commission,
    compute_per_segment_rounded,
    half_up,
    normalize_tiers,
    rate_at,
)

__all__ = [
    "BASIS_POINTS",
    "CommissionError",
    "CommissionResult",
    "EmptyTierError",
    "NegativeAmountError",
    "Segment",
    "Tier",
    "TierOrderError",
    "allocate",
    "allocate_equal",
    "brute_force_commission",
    "compute_commission",
    "compute_per_segment_rounded",
    "half_up",
    "normalize_tiers",
    "rate_at",
]
