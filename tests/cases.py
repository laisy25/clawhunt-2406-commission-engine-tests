"""用例矩阵（单一事实来源）。

测试与测试清单都由本模块生成，保证「清单里写的期望」就是「测试断言的期望」。
每条用例：

* ``id``      —— 稳定的用例编号，测试 id 与清单行一致；
* ``title``   —— 一句话说明这条用例卡的是哪个边界；
* ``inputs``  —— 直接展开成 ``compute_commission(**inputs)`` 的关键字参数；
* ``expect``  —— 需要断言的字段（子集）：``net_cents`` / ``exact``（[分子, 分母]）/
  ``rounded_cents`` / ``payable_cents`` / ``cap_applied`` / ``segments``（[(段金额, 费率)]）/
  ``per_segment_rounded``（逐段取整口径的值，用于对比）/ ``error``（异常类名）。

金额单位一律为「分」，费率为「万分比」。
"""

from __future__ import annotations

from typing import Any

# 标准三档：0~1 万 5%，1 万~5 万 8%，5 万以上 10%
T3: list[dict[str, int]] = [
    {"start_cents": 0, "rate_bp": 500},
    {"start_cents": 10_000, "rate_bp": 800},
    {"start_cents": 50_000, "rate_bp": 1000},
]


def _case(case_id: str, title: str, inputs: dict[str, Any], **expect: Any) -> dict[str, Any]:
    return {"id": case_id, "title": title, "inputs": inputs, "expect": expect}


# ---------------------------------------------------------------------------
# ① 阶梯临界
# ---------------------------------------------------------------------------
TIER_CASES: list[dict[str, Any]] = [
    _case(
        "T01",
        "累计正好等于第二档起点（1 万），全部落在第一档",
        {"gross_cents": 10_000, "tiers": T3},
        net_cents=10_000,
        exact=[500, 1],
        rounded_cents=500,
        payable_cents=500,
        segments=[(10_000, 500)],
    ),
    _case(
        "T02",
        "累计正好等于第三档起点（5 万），第三档金额为 0",
        {"gross_cents": 50_000, "tiers": T3},
        net_cents=50_000,
        exact=[3700, 1],
        payable_cents=3700,
        segments=[(10_000, 500), (40_000, 800)],
    ),
    _case(
        "T03",
        "差 1 分到第二档（9999），仍在第一档",
        {"gross_cents": 9_999, "tiers": T3},
        net_cents=9_999,
        exact=[9999, 20],
        rounded_cents=500,
        payable_cents=500,
        segments=[(9_999, 500)],
    ),
    _case(
        "T04",
        "差 1 分跨过第二档起点（10001），多出的 1 分按 8% 计提",
        {"gross_cents": 10_001, "tiers": T3},
        net_cents=10_001,
        exact=[12502, 25],
        rounded_cents=500,
        payable_cents=500,
        segments=[(10_000, 500), (1, 800)],
    ),
    _case(
        "T05",
        "单笔跨越 3 个档位（12 万）",
        {"gross_cents": 120_000, "tiers": T3},
        net_cents=120_000,
        exact=[10700, 1],
        payable_cents=10700,
        segments=[(10_000, 500), (40_000, 800), (70_000, 1000)],
    ),
    _case(
        "T06",
        "差 1 分到第三档（49999）",
        {"gross_cents": 49_999, "tiers": T3},
        net_cents=49_999,
        exact=[92498, 25],
        rounded_cents=3700,
        payable_cents=3700,
        segments=[(10_000, 500), (39_999, 800)],
    ),
    _case(
        "T07",
        "刚跨过第三档起点 1 分（50001）",
        {"gross_cents": 50_001, "tiers": T3},
        net_cents=50_001,
        exact=[37001, 10],
        rounded_cents=3700,
        payable_cents=3700,
        segments=[(10_000, 500), (40_000, 800), (1, 1000)],
    ),
    _case(
        "T08",
        "金额远大于所有档位（20 万），只由最高档兜底",
        {"gross_cents": 200_000, "tiers": T3},
        net_cents=200_000,
        exact=[18700, 1],
        payable_cents=18700,
        segments=[(10_000, 500), (40_000, 800), (150_000, 1000)],
    ),
    _case(
        "T09",
        "第一档内 1 分：0.05 分向下取整为 0",
        {"gross_cents": 1, "tiers": T3},
        net_cents=1,
        exact=[1, 20],
        rounded_cents=0,
        payable_cents=0,
        segments=[(1, 500)],
    ),
    _case(
        "T10",
        "费率随档位下降（10%→5%），仍按段累进",
        {"gross_cents": 10_000, "tiers": [{"start_cents": 0, "rate_bp": 1000}, {"start_cents": 5000, "rate_bp": 500}]},
        net_cents=10_000,
        exact=[750, 1],
        payable_cents=750,
        segments=[(5_000, 1000), (5_000, 500)],
    ),
    _case(
        "T11",
        "单档覆盖全部金额（2.5%）",
        {"gross_cents": 40_000, "tiers": [{"start_cents": 0, "rate_bp": 250}]},
        exact=[1000, 1],
        payable_cents=1000,
        segments=[(40_000, 250)],
    ),
    _case(
        "T12",
        "档位起点非整万（12345 分）的跨档",
        {"gross_cents": 20_000, "tiers": [{"start_cents": 0, "rate_bp": 300}, {"start_cents": 12_345, "rate_bp": 900}]},
        exact=[10593, 10],
        rounded_cents=1059,
        payable_cents=1059,
        segments=[(12_345, 300), (7_655, 900)],
    ),
]

# ---------------------------------------------------------------------------
# ② 取整
# ---------------------------------------------------------------------------
ROUNDING_CASES: list[dict[str, Any]] = [
    _case(
        "R01",
        "段金额×费率恰好 0.5 分 → half-up 进 1 分",
        {"gross_cents": 1, "tiers": [{"start_cents": 0, "rate_bp": 5000}]},
        exact=[1, 2],
        rounded_cents=1,
        payable_cents=1,
    ),
    _case(
        "R02",
        "段金额×费率 0.49 分 → 取整为 0",
        {"gross_cents": 1, "tiers": [{"start_cents": 0, "rate_bp": 4900}]},
        exact=[49, 100],
        rounded_cents=0,
        payable_cents=0,
    ),
    _case(
        "R03",
        "1.5 分 → half-up 进 2 分",
        {"gross_cents": 3, "tiers": [{"start_cents": 0, "rate_bp": 5000}]},
        exact=[3, 2],
        rounded_cents=2,
        payable_cents=2,
    ),
    _case(
        "R04",
        "两段各 0.5 分：末尾一次取整得 1 分，逐段取整会得 2 分",
        {"gross_cents": 2, "tiers": [{"start_cents": 0, "rate_bp": 5000}, {"start_cents": 1, "rate_bp": 5000}]},
        exact=[1, 1],
        payable_cents=1,
        per_segment_rounded=2,
    ),
    _case(
        "R05",
        "三段各 0.25 分：末尾取整得 1 分，逐段取整得 0 分",
        {
            "gross_cents": 3,
            "tiers": [
                {"start_cents": 0, "rate_bp": 2500},
                {"start_cents": 1, "rate_bp": 2500},
                {"start_cents": 2, "rate_bp": 2500},
            ],
        },
        exact=[3, 4],
        rounded_cents=1,
        payable_cents=1,
        per_segment_rounded=0,
    ),
    _case(
        "R06",
        "整分无取整（10%）",
        {"gross_cents": 100, "tiers": [{"start_cents": 0, "rate_bp": 1000}]},
        exact=[10, 1],
        rounded_cents=10,
        payable_cents=10,
    ),
    _case(
        "R07",
        "3.33% 的三位小数（333.1665 分）→ 333 分",
        {"gross_cents": 10_005, "tiers": [{"start_cents": 0, "rate_bp": 333}]},
        exact=[666333, 2000],
        rounded_cents=333,
        payable_cents=333,
    ),
    _case(
        "R08",
        "多段合计 5.5 分 → 6 分（末尾一次 half-up）",
        {"gross_cents": 11, "tiers": [{"start_cents": 0, "rate_bp": 5000}, {"start_cents": 10, "rate_bp": 5000}]},
        exact=[11, 2],
        rounded_cents=6,
        payable_cents=6,
    ),
    _case(
        "R09",
        "0.9999 分 → 1 分（不足 1 分但越半）",
        {"gross_cents": 3, "tiers": [{"start_cents": 0, "rate_bp": 3333}]},
        exact=[9999, 10000],
        rounded_cents=1,
        payable_cents=1,
    ),
    _case(
        "R10",
        "三段各 0.5 分共 1.5 分：末尾取整 2 分，逐段取整 3 分",
        {
            "gross_cents": 6,
            "tiers": [
                {"start_cents": 0, "rate_bp": 2500},
                {"start_cents": 2, "rate_bp": 2500},
                {"start_cents": 4, "rate_bp": 2500},
            ],
        },
        exact=[3, 2],
        rounded_cents=2,
        payable_cents=2,
        per_segment_rounded=3,
    ),
]

# ---------------------------------------------------------------------------
# ③ 分配尾差
# ---------------------------------------------------------------------------
ALLOCATION_CASES: list[dict[str, Any]] = [
    _case("A01", "1 分钱分给 3 人：第一人拿 1 分，其余 0", {"total_cents": 1, "weights": [1, 1, 1]}, parts=[1, 0, 0]),
    _case("A02", "1 分按 1:2:3 分配：小数部分最大者（权重 3）得 1 分", {"total_cents": 1, "weights": [1, 2, 3]}, parts=[0, 0, 1]),
    _case("A03", "负数扣回 1 分给 3 人：第一人扣 1 分", {"total_cents": -1, "weights": [1, 1, 1]}, parts=[-1, 0, 0]),
    _case("A04", "负数扣回 7 分给 3 人：-3/-2/-2，合计 -7", {"total_cents": -7, "weights": [1, 1, 1]}, parts=[-3, -2, -2]),
    _case("A05", "待分配 0 分：全部为 0", {"total_cents": 0, "weights": [1, 1, 1]}, parts=[0, 0, 0]),
    _case("A06", "100 分按 1:2:3：17/33/50", {"total_cents": 100, "weights": [1, 2, 3]}, parts=[17, 33, 50]),
    _case("A07", "100 分 3 人等分：34/33/33", {"total_cents": 100, "weights": [1, 1, 1]}, parts=[34, 33, 33]),
    _case("A08", "含 0 权重的人：不参与分配且拿 0", {"total_cents": 5, "weights": [1, 0, 1]}, parts=[3, 0, 2]),
    _case("A09", "1000 分按 7:11:13，两分余数按小数部分分配", {"total_cents": 1000, "weights": [7, 11, 13]}, parts=[226, 355, 419]),
    _case("A10", "空权重数组：拒绝", {"total_cents": 0, "weights": []}, error="CommissionError"),
    _case("A11", "权重全 0：拒绝", {"total_cents": 100, "weights": [0, 0, 0]}, error="CommissionError"),
    _case("A12", "负权重：拒绝", {"total_cents": 100, "weights": [1, -1]}, error="CommissionError"),
    _case("A13", "负数 100 分按 1:2:3 扣回：-17/-33/-50", {"total_cents": -100, "weights": [1, 2, 3]}, parts=[-17, -33, -50]),
    _case("A14", "等分 -7 分给 3 人", {"total_cents": -7, "people": 3}, parts=[-3, -2, -2]),
    _case("A15", "等分人数为 0：拒绝", {"total_cents": 7, "people": 0}, error="CommissionError"),
]

# ---------------------------------------------------------------------------
# ④ 封顶
# ---------------------------------------------------------------------------
CAP_CASES: list[dict[str, Any]] = [
    _case("C01", "本笔正好达到封顶（1300=1300）：不截断", {"gross_cents": 20_000, "tiers": T3, "cap_cents": 1300}, rounded_cents=1300, payable_cents=1300, cap_applied=False),
    _case("C02", "已超过封顶 1 分：按封顶 1299 付", {"gross_cents": 20_000, "tiers": T3, "cap_cents": 1299}, rounded_cents=1300, payable_cents=1299, cap_applied=True),
    _case("C03", "封顶为 0：一律不计提", {"gross_cents": 20_000, "tiers": T3, "cap_cents": 0}, rounded_cents=1300, payable_cents=0, cap_applied=True),
    _case("C04", "不封顶（None）：按计算值付", {"gross_cents": 20_000, "tiers": T3, "cap_cents": None}, rounded_cents=1300, payable_cents=1300, cap_applied=False),
    _case("C05", "封顶远高于提成：不生效", {"gross_cents": 20_000, "tiers": T3, "cap_cents": 5000}, rounded_cents=1300, payable_cents=1300, cap_applied=False),
    _case("C06", "提成为 0、封顶 1：不会被抬到 1", {"gross_cents": 1, "tiers": T3, "cap_cents": 1}, rounded_cents=0, payable_cents=0, cap_applied=False),
    _case("C07", "封顶为负：拒绝", {"gross_cents": 20_000, "tiers": T3, "cap_cents": -1}, error="CommissionError"),
    _case("C08", "金额 0、封顶 0", {"gross_cents": 0, "tiers": T3, "cap_cents": 0}, rounded_cents=0, payable_cents=0, cap_applied=False),
    _case("C09", "先取整再封顶：1.5 分取整 2 分、封顶 1 分", {"gross_cents": 3, "tiers": [{"start_cents": 0, "rate_bp": 5000}], "cap_cents": 1}, rounded_cents=2, payable_cents=1, cap_applied=True),
]

# ---------------------------------------------------------------------------
# ⑤ 折扣与押金
# ---------------------------------------------------------------------------
DISCOUNT_CASES: list[dict[str, Any]] = [
    _case("D01", "无折扣：净额等于回款", {"gross_cents": 20_000, "tiers": T3, "discount_cents": 0}, net_cents=20_000, payable_cents=1300),
    _case("D02", "折扣后净额正好等于档位上限（10000）", {"gross_cents": 20_000, "tiers": T3, "discount_cents": 10_000}, net_cents=10_000, exact=[500, 1], payable_cents=500, segments=[(10_000, 500)]),
    _case("D03", "折扣后净额越过档位上限 1 分（10001）", {"gross_cents": 20_001, "tiers": T3, "discount_cents": 10_000}, net_cents=10_001, exact=[12502, 25], payable_cents=500, segments=[(10_000, 500), (1, 800)]),
    _case("D04", "折扣等于回款：净额 0", {"gross_cents": 15_000, "tiers": T3, "discount_cents": 15_000}, net_cents=0, payable_cents=0, segments=[]),
    _case("D05", "折扣大于回款：拒绝", {"gross_cents": 10_000, "tiers": T3, "discount_cents": 10_001}, error="CommissionError"),
    _case("D06", "净额超出全部档位（20 万）", {"gross_cents": 200_000, "tiers": T3}, net_cents=200_000, payable_cents=18700),
    _case("D07", "回款全部为押金：不计提", {"gross_cents": 15_000, "tiers": T3, "deposit_cents": 15_000}, net_cents=0, payable_cents=0, segments=[]),
    _case("D08", "部分押金（5000）：押金不进基数", {"gross_cents": 15_000, "tiers": T3, "deposit_cents": 5000}, net_cents=10_000, payable_cents=500),
    _case("D09", "折扣与押金叠加", {"gross_cents": 30_000, "tiers": T3, "discount_cents": 5000, "deposit_cents": 5000}, net_cents=20_000, payable_cents=1300),
    _case("D10", "折扣为负：拒绝", {"gross_cents": 15_000, "tiers": T3, "discount_cents": -1}, error="NegativeAmountError"),
    _case("D11", "押金为负：拒绝", {"gross_cents": 15_000, "tiers": T3, "deposit_cents": -1}, error="NegativeAmountError"),
    _case("D12", "折扣 5001 后净额差 1 分到档位（9999）", {"gross_cents": 15_000, "tiers": T3, "discount_cents": 5001}, net_cents=9999, exact=[9999, 20], payable_cents=500),
    _case("D13", "净额只剩 1 分：取整为 0", {"gross_cents": 100_000, "tiers": T3, "discount_cents": 99_999}, net_cents=1, payable_cents=0),
    _case("D14", "折扣与押金之和恰好等于回款", {"gross_cents": 10_000, "tiers": T3, "discount_cents": 4000, "deposit_cents": 6000}, net_cents=0, payable_cents=0),
    _case("D15", "折扣金额本身恰好等于档位上限（折扣 10000 = 第一档上限），净额 15000", {"gross_cents": 25_000, "tiers": T3, "discount_cents": 10_000}, net_cents=15_000, exact=[900, 1], payable_cents=900, segments=[(10_000, 500), (5_000, 800)]),
]

# ---------------------------------------------------------------------------
# ⑥ 零与异常
# ---------------------------------------------------------------------------
EDGE_CASES: list[dict[str, Any]] = [
    _case("E01", "基数为 0：不提计、无分段", {"gross_cents": 0, "tiers": T3}, net_cents=0, rounded_cents=0, payable_cents=0, segments=[]),
    _case("E02", "空阶梯数组：拒绝", {"gross_cents": 0, "tiers": []}, error="EmptyTierError"),
    _case("E03", "第一档起点不是 0：拒绝", {"gross_cents": 1000, "tiers": [{"start_cents": 1000, "rate_bp": 500}]}, error="TierOrderError"),
    _case("E04", "档位起点重复（不严格递增）：拒绝", {"gross_cents": 2000, "tiers": [{"start_cents": 0, "rate_bp": 500}, {"start_cents": 0, "rate_bp": 800}]}, error="TierOrderError"),
    _case("E05", "档位起点回退（不递增）：拒绝", {"gross_cents": 3000, "tiers": [{"start_cents": 0, "rate_bp": 500}, {"start_cents": 5000, "rate_bp": 800}, {"start_cents": 2000, "rate_bp": 900}]}, error="TierOrderError"),
    _case("E06", "费率为负：拒绝", {"gross_cents": 1000, "tiers": [{"start_cents": 0, "rate_bp": -1}]}, error="CommissionError"),
    _case("E07", "费率超过 10000 万分比：拒绝", {"gross_cents": 1000, "tiers": [{"start_cents": 0, "rate_bp": 10_001}]}, error="CommissionError"),
    _case("E08", "负数回款：拒绝", {"gross_cents": -1, "tiers": T3}, error="NegativeAmountError"),
    _case("E09", "回款传了小数（非整数分）：拒绝", {"gross_cents": 99.5, "tiers": T3}, error="CommissionError"),
    _case("E10", "阶梯传 None：拒绝", {"gross_cents": 1000, "tiers": None}, error="EmptyTierError"),
    _case("E11", "阶梯传非可迭代对象：拒绝", {"gross_cents": 1000, "tiers": 42}, error="CommissionError"),
    _case("E12", "Tier 对象与字典混用：正常计算", {"gross_cents": 1000, "tiers": ["TIER_0_500", {"start_cents": 500, "rate_bp": 800}]}, exact=[65, 1], payable_cents=65, segments=[(500, 500), (500, 800)]),
    _case("E13", "档位字典缺字段：拒绝", {"gross_cents": 1000, "tiers": [{"start_cents": 0}]}, error="CommissionError"),
    _case("E14", "档位格式不支持（传字符串）：拒绝", {"gross_cents": 1000, "tiers": ["oops"]}, error="CommissionError"),
    _case("E15", "封顶传了非整数：拒绝", {"gross_cents": 1000, "tiers": T3, "cap_cents": "100"}, error="CommissionError"),
    _case("E16", "十亿分级别的大额（只走最高档）", {"gross_cents": 1_000_000_000, "tiers": T3}, exact=[99998700, 1], payable_cents=99998700),
    _case("E17", "折扣与押金之和超过回款：拒绝", {"gross_cents": 10_000, "tiers": T3, "discount_cents": 6000, "deposit_cents": 5000}, error="CommissionError"),
    _case("E18", "档位起点为负：拒绝", {"gross_cents": 1000, "tiers": [{"start_cents": -1, "rate_bp": 500}]}, error="TierOrderError"),
]

ALL_CASES: list[dict[str, Any]] = [
    *TIER_CASES,
    *ROUNDING_CASES,
    *ALLOCATION_CASES,
    *CAP_CASES,
    *DISCOUNT_CASES,
    *EDGE_CASES,
]

# E12 用字符串占位表示 Tier 对象，执行前替换成真正的 commcalc.Tier
TIER_PLACEHOLDER = "TIER_0_500"
