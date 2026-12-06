"""由用例矩阵生成「测试清单」Markdown。

清单与测试共用 ``tests/cases.py``，因此清单里写的输入与期望就是测试断言的输入与期望，
不会出现「文档改了、用例没改」的漂移。生成物比对由 ``tests/test_catalog.py`` 守护。
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:  # 允许 python tools/gen_catalog.py 直接运行
    sys.path.insert(0, str(REPO_ROOT))

from tests.cases import ALL_CASES, ALLOCATION_CASES, CAP_CASES, DISCOUNT_CASES, EDGE_CASES, ROUNDING_CASES, TIER_CASES
from tests.support import describe_case, describe_expect

CATALOG_PATH = REPO_ROOT / "docs" / "test-catalog.md"

GROUPS: list[tuple[str, str, list[dict]]] = [
    ("① 阶梯临界", "累计正好等于档位起点、差 1 分跨档、单笔跨越 3 个档位", TIER_CASES),
    ("② 取整", "段金额×费率恰好 0.5 分、多段只在末尾取整一次（与逐段取整对照）", ROUNDING_CASES),
    ("③ 分配尾差", "1 分钱分给 3 人、负数扣回的分配", ALLOCATION_CASES),
    ("④ 封顶", "本笔正好达到封顶、已超过封顶、封顶为 0", CAP_CASES),
    ("⑤ 折扣与押金", "折扣正好等于档位上限（金额口径 D15、净额口径 D02）、净额超出全部档位（D06）", DISCOUNT_CASES),
    ("⑥ 零与异常", "基数为 0、全部为押金、负数输入、空阶梯数组", EDGE_CASES),
]

PROPERTIES: list[tuple[str, str, str]] = [
    ("P1", "分配守恒", "任意合法输入下，每人金额之和等于可计提金额（含负数扣回）"),
    ("P2", "确定性", "同一输入重复计算，结果字段级完全相同（含精确分数与分段）"),
    ("P3", "单调性", "折扣与封顶固定时，增加回款金额提成不减少"),
    ("P4", "暴力一致", "金额 ≤100000 分时，跨档结果与逐分累加的暴力算法一致"),
]


def render_catalog() -> str:
    """渲染完整清单文本（幂等，不含时间戳）。"""

    total = len(ALL_CASES)
    lines: list[str] = [
        "# 提成计算引擎 · 测试清单",
        "",
        "> 本文件由 `python tools/gen_catalog.py` 从 `tests/cases.py` 生成；"
        "清单里的「输入」「期望输出」就是测试断言的同一份数据，"
        "`tests/test_catalog.py` 会校验生成物没有过期。",
        "",
        "## 引擎口径（断言依据）",
        "",
        "- 金额单位：整数「分」；费率单位：整数「万分比」(bp)，500 = 5.00%，全程无浮点。",
        "- 阶梯为累进制：每档只对落在 `[起档, 下一档起点)` 的金额计提，档位起点含本数。",
        "- 取整：用 `Fraction` 累加全部段的精确值，**只在末尾一次性** half-up（四舍五入）到分。",
        "- 基数：`净额 = 回款 - 折扣 - 押金`，押金不计提；净额为 0 时提成 0。",
        "- 封顶：先取整再封顶，`payable = min(rounded, cap)`；封顶为 0 即本期不计提；"
        "封顶是上限不是保底。",
        "- 分配：按权重取整，余数按小数部分从大到小、同余数按序号先后分配；"
        "负数扣回按绝对值同规则分配后整体取负，子项之和恒等于待分配金额。",
        "- 异常：负数金额抛 `NegativeAmountError`，空阶梯抛 `EmptyTierError`，"
        "档位顺序/起点非法抛 `TierOrderError`，其余非法输入抛 `CommissionError`。",
        "",
        "## 规模",
        "",
        f"- 参数化用例：**{total} 条**（分布在 6 个测试模块，每条都有独立用例编号）。",
        f"- 属性测试：**{len(PROPERTIES)} 条**（hypothesis，见下表与 `tests/test_properties.py`）。",
        "- 覆盖率要求：引擎模块 `commcalc/engine.py` 行覆盖率 ≥95%，CI 用 `--fail-under=95` 卡门。",
        "",
    ]

    for title, note, cases in GROUPS:
        lines.append(f"## {title}（{len(cases)} 条）")
        lines.append("")
        lines.append(note)
        lines.append("")
        lines.append("| 用例 | 场景 | 输入 | 期望输出 |")
        lines.append("| --- | --- | --- | --- |")
        for case in cases:
            lines.append(
                f"| {case['id']} | {case['title']} | `{describe_case(case)}` | {describe_expect(case)} |"
            )
        lines.append("")

    lines.append(f"## ⑦ 属性测试（{len(PROPERTIES)} 条）")
    lines.append("")
    lines.append("| 编号 | 性质 | 断言内容 | 生成策略 |")
    lines.append("| --- | --- | --- | --- |")
    strategies = {
        "P1": "total ∈ [-10⁶,10⁶]，权重 1~6 个、取值 0~100 且不全为 0，200 例",
        "P2": "回款 0~10⁶、折扣 0~3000、封顶 0~5000 或 None、随机阶梯，150 例",
        "P3": "回款与增幅各 0~2×10⁵、折扣 0~3000、封顶 0~5000，200 例",
        "P4": "净额 0~10⁵、随机阶梯（起点递增、费率任意），60 例",
    }
    for code, name, detail in PROPERTIES:
        lines.append(f"| {code} | {name} | {detail} | {strategies[code]} |")
    lines.append("")
    lines.append("## 复跑方法")
    lines.append("")
    lines.append("```bash")
    lines.append("python -m pip install -r requirements.txt")
    lines.append("python -m pytest")
    lines.append("python -m coverage run --branch --source=commcalc -m pytest")
    lines.append("python -m coverage report -m --fail-under=95")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    CATALOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CATALOG_PATH.write_text(render_catalog(), encoding="utf-8", newline="\n")
    print(f"已写入 {CATALOG_PATH}（{len(ALL_CASES)} 条用例 + {len(PROPERTIES)} 条属性测试）")


if __name__ == "__main__":
    main()
