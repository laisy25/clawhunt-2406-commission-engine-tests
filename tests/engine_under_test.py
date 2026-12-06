"""被测引擎的唯一绑定点（SUT seam）。

本单不交付客户的提成引擎：验收要求的是**测试集**，订单也允许「依赖：无，可先用接口桩或 mock」。
所以 `commcalc/engine.py` 是按验收口径写的参考实现，用途是给 79 条用例一个可执行对象，
并把「期望值」锚定成可核对的口径；**用例的期望值来自口径手算与独立复核，不来自这个实现**。

换成客户现有引擎时只改这一个文件，其余用例与断言一行都不用动：

```python
from my_client_engine import compute_commission, compute_per_segment_rounded, allocate, allocate_equal
```

对接契约（最小接口，四个函数）：

| 函数 | 语义 | 用例依赖的返回内容 |
| --- | --- | --- |
| `compute_commission(gross_cents, *, tiers, discount_cents, deposit_cents, cap_cents)` | 算一笔提成 | `net_cents`、`exact_cents`（Fraction）、`rounded_cents`、`payable_cents`、`cap_applied`、`segments`（含 amount_cents/rate_bp） |
| `compute_per_segment_rounded(...)` | 逐段取整的对照口径 | 整数分，用于 R04/R05/R10 的差异对比 |
| `allocate(total_cents, weights)` | 按权重分尾差 | 整数列表，长度等于权重个数 |
| `allocate_equal(total_cents, people)` | 等分 | 整数列表，长度等于人数 |

客户引擎若只暴露最终金额（没有 `exact_cents`/`segments`），适配层可把这几项置为 `None`，
对应字段断言会跳过；金额类断言（`payable_cents`）与 4 条属性测试仍然全部有效。
异常断言按 `CommissionError` 家族映射：适配层需把客户引擎的入参异常转成同名异常
（`NegativeAmountError` / `EmptyTierError` / `TierOrderError` / `CommissionError`）。
"""

from __future__ import annotations

from commcalc.engine import (
    allocate,
    allocate_equal,
    compute_commission,
    compute_per_segment_rounded,
)

__all__ = [
    "allocate",
    "allocate_equal",
    "compute_commission",
    "compute_per_segment_rounded",
]
