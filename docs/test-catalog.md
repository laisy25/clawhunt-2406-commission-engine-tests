# 提成计算引擎 · 测试清单

> 本文件由 `python tools/gen_catalog.py` 从 `tests/cases.py` 生成；清单里的「输入」「期望输出」就是测试断言的同一份数据，`tests/test_catalog.py` 会校验生成物没有过期。

## 引擎口径（断言依据）

- 金额单位：整数「分」；费率单位：整数「万分比」(bp)，500 = 5.00%，全程无浮点。
- 阶梯为累进制：每档只对落在 `[起档, 下一档起点)` 的金额计提，档位起点含本数。
- 取整：用 `Fraction` 累加全部段的精确值，**只在末尾一次性** half-up（四舍五入）到分。
- 基数：`净额 = 回款 - 折扣 - 押金`，押金不计提；净额为 0 时提成 0。
- 封顶：先取整再封顶，`payable = min(rounded, cap)`；封顶为 0 即本期不计提；封顶是上限不是保底。
- 分配：按权重取整，余数按小数部分从大到小、同余数按序号先后分配；负数扣回按绝对值同规则分配后整体取负，子项之和恒等于待分配金额。
- 异常：负数金额抛 `NegativeAmountError`，空阶梯抛 `EmptyTierError`，档位顺序/起点非法抛 `TierOrderError`，其余非法输入抛 `CommissionError`。

## 规模

- 参数化用例：**78 条**（分布在 6 个测试模块，每条都有独立用例编号）。
- 属性测试：**4 条**（hypothesis，见下表与 `tests/test_properties.py`）。
- 覆盖率要求：引擎模块 `commcalc/engine.py` 行覆盖率 ≥95%，CI 用 `--fail-under=95` 卡门。

## ① 阶梯临界（12 条）

累计正好等于档位起点、差 1 分跨档、单笔跨越 3 个档位

| 用例 | 场景 | 输入 | 期望输出 |
| --- | --- | --- | --- |
| T01 | 累计正好等于第二档起点（1 万），全部落在第一档 | `gross=10000, tiers=[(0,500), (10000,800), (50000,1000)]` | net_cents 10000；精确 500/1 分；rounded_cents 500；payable_cents 500；分段 10000@500bp |
| T02 | 累计正好等于第三档起点（5 万），第三档金额为 0 | `gross=50000, tiers=[(0,500), (10000,800), (50000,1000)]` | net_cents 50000；精确 3700/1 分；payable_cents 3700；分段 10000@500bp+40000@800bp |
| T03 | 差 1 分到第二档（9999），仍在第一档 | `gross=9999, tiers=[(0,500), (10000,800), (50000,1000)]` | net_cents 9999；精确 9999/20 分；rounded_cents 500；payable_cents 500；分段 9999@500bp |
| T04 | 差 1 分跨过第二档起点（10001），多出的 1 分按 8% 计提 | `gross=10001, tiers=[(0,500), (10000,800), (50000,1000)]` | net_cents 10001；精确 12502/25 分；rounded_cents 500；payable_cents 500；分段 10000@500bp+1@800bp |
| T05 | 单笔跨越 3 个档位（12 万） | `gross=120000, tiers=[(0,500), (10000,800), (50000,1000)]` | net_cents 120000；精确 10700/1 分；payable_cents 10700；分段 10000@500bp+40000@800bp+70000@1000bp |
| T06 | 差 1 分到第三档（49999） | `gross=49999, tiers=[(0,500), (10000,800), (50000,1000)]` | net_cents 49999；精确 92498/25 分；rounded_cents 3700；payable_cents 3700；分段 10000@500bp+39999@800bp |
| T07 | 刚跨过第三档起点 1 分（50001） | `gross=50001, tiers=[(0,500), (10000,800), (50000,1000)]` | net_cents 50001；精确 37001/10 分；rounded_cents 3700；payable_cents 3700；分段 10000@500bp+40000@800bp+1@1000bp |
| T08 | 金额远大于所有档位（20 万），只由最高档兜底 | `gross=200000, tiers=[(0,500), (10000,800), (50000,1000)]` | net_cents 200000；精确 18700/1 分；payable_cents 18700；分段 10000@500bp+40000@800bp+150000@1000bp |
| T09 | 第一档内 1 分：0.05 分向下取整为 0 | `gross=1, tiers=[(0,500), (10000,800), (50000,1000)]` | net_cents 1；精确 1/20 分；rounded_cents 0；payable_cents 0；分段 1@500bp |
| T10 | 费率随档位下降（10%→5%），仍按段累进 | `gross=10000, tiers=[(0,1000), (5000,500)]` | net_cents 10000；精确 750/1 分；payable_cents 750；分段 5000@1000bp+5000@500bp |
| T11 | 单档覆盖全部金额（2.5%） | `gross=40000, tiers=[(0,250)]` | 精确 1000/1 分；payable_cents 1000；分段 40000@250bp |
| T12 | 档位起点非整万（12345 分）的跨档 | `gross=20000, tiers=[(0,300), (12345,900)]` | 精确 10593/10 分；rounded_cents 1059；payable_cents 1059；分段 12345@300bp+7655@900bp |

## ② 取整（10 条）

段金额×费率恰好 0.5 分、多段只在末尾取整一次（与逐段取整对照）

| 用例 | 场景 | 输入 | 期望输出 |
| --- | --- | --- | --- |
| R01 | 段金额×费率恰好 0.5 分 → half-up 进 1 分 | `gross=1, tiers=[(0,5000)]` | 精确 1/2 分；rounded_cents 1；payable_cents 1 |
| R02 | 段金额×费率 0.49 分 → 取整为 0 | `gross=1, tiers=[(0,4900)]` | 精确 49/100 分；rounded_cents 0；payable_cents 0 |
| R03 | 1.5 分 → half-up 进 2 分 | `gross=3, tiers=[(0,5000)]` | 精确 3/2 分；rounded_cents 2；payable_cents 2 |
| R04 | 两段各 0.5 分：末尾一次取整得 1 分，逐段取整会得 2 分 | `gross=2, tiers=[(0,5000), (1,5000)]` | 精确 1/1 分；payable_cents 1；逐段取整口径 2 分 |
| R05 | 三段各 0.25 分：末尾取整得 1 分，逐段取整得 0 分 | `gross=3, tiers=[(0,2500), (1,2500), (2,2500)]` | 精确 3/4 分；rounded_cents 1；payable_cents 1；逐段取整口径 0 分 |
| R06 | 整分无取整（10%） | `gross=100, tiers=[(0,1000)]` | 精确 10/1 分；rounded_cents 10；payable_cents 10 |
| R07 | 3.33% 的三位小数（333.1665 分）→ 333 分 | `gross=10005, tiers=[(0,333)]` | 精确 666333/2000 分；rounded_cents 333；payable_cents 333 |
| R08 | 多段合计 5.5 分 → 6 分（末尾一次 half-up） | `gross=11, tiers=[(0,5000), (10,5000)]` | 精确 11/2 分；rounded_cents 6；payable_cents 6 |
| R09 | 0.9999 分 → 1 分（不足 1 分但越半） | `gross=3, tiers=[(0,3333)]` | 精确 9999/10000 分；rounded_cents 1；payable_cents 1 |
| R10 | 三段各 0.5 分共 1.5 分：末尾取整 2 分，逐段取整 3 分 | `gross=6, tiers=[(0,2500), (2,2500), (4,2500)]` | 精确 3/2 分；rounded_cents 2；payable_cents 2；逐段取整口径 3 分 |

## ③ 分配尾差（15 条）

1 分钱分给 3 人、负数扣回的分配

| 用例 | 场景 | 输入 | 期望输出 |
| --- | --- | --- | --- |
| A01 | 1 分钱分给 3 人：第一人拿 1 分，其余 0 | `total=1, weights=[1, 1, 1]` | 分配 1/0/0 |
| A02 | 1 分按 1:2:3 分配：小数部分最大者（权重 3）得 1 分 | `total=1, weights=[1, 2, 3]` | 分配 0/0/1 |
| A03 | 负数扣回 1 分给 3 人：第一人扣 1 分 | `total=-1, weights=[1, 1, 1]` | 分配 -1/0/0 |
| A04 | 负数扣回 7 分给 3 人：-3/-2/-2，合计 -7 | `total=-7, weights=[1, 1, 1]` | 分配 -3/-2/-2 |
| A05 | 待分配 0 分：全部为 0 | `total=0, weights=[1, 1, 1]` | 分配 0/0/0 |
| A06 | 100 分按 1:2:3：17/33/50 | `total=100, weights=[1, 2, 3]` | 分配 17/33/50 |
| A07 | 100 分 3 人等分：34/33/33 | `total=100, weights=[1, 1, 1]` | 分配 34/33/33 |
| A08 | 含 0 权重的人：不参与分配且拿 0 | `total=5, weights=[1, 0, 1]` | 分配 3/0/2 |
| A09 | 1000 分按 7:11:13，两分余数按小数部分分配 | `total=1000, weights=[7, 11, 13]` | 分配 226/355/419 |
| A10 | 空权重数组：拒绝 | `total=0, weights=[]` | 抛 CommissionError |
| A11 | 权重全 0：拒绝 | `total=100, weights=[0, 0, 0]` | 抛 CommissionError |
| A12 | 负权重：拒绝 | `total=100, weights=[1, -1]` | 抛 CommissionError |
| A13 | 负数 100 分按 1:2:3 扣回：-17/-33/-50 | `total=-100, weights=[1, 2, 3]` | 分配 -17/-33/-50 |
| A14 | 等分 -7 分给 3 人 | `total=-7, people=3` | 分配 -3/-2/-2 |
| A15 | 等分人数为 0：拒绝 | `total=7, people=0` | 抛 CommissionError |

## ④ 封顶（9 条）

本笔正好达到封顶、已超过封顶、封顶为 0

| 用例 | 场景 | 输入 | 期望输出 |
| --- | --- | --- | --- |
| C01 | 本笔正好达到封顶（1300=1300）：不截断 | `gross=20000, cap=1300, tiers=[(0,500), (10000,800), (50000,1000)]` | rounded_cents 1300；payable_cents 1300；封顶生效 否 |
| C02 | 已超过封顶 1 分：按封顶 1299 付 | `gross=20000, cap=1299, tiers=[(0,500), (10000,800), (50000,1000)]` | rounded_cents 1300；payable_cents 1299；封顶生效 是 |
| C03 | 封顶为 0：一律不计提 | `gross=20000, cap=0, tiers=[(0,500), (10000,800), (50000,1000)]` | rounded_cents 1300；payable_cents 0；封顶生效 是 |
| C04 | 不封顶（None）：按计算值付 | `gross=20000, cap=None, tiers=[(0,500), (10000,800), (50000,1000)]` | rounded_cents 1300；payable_cents 1300；封顶生效 否 |
| C05 | 封顶远高于提成：不生效 | `gross=20000, cap=5000, tiers=[(0,500), (10000,800), (50000,1000)]` | rounded_cents 1300；payable_cents 1300；封顶生效 否 |
| C06 | 提成为 0、封顶 1：不会被抬到 1 | `gross=1, cap=1, tiers=[(0,500), (10000,800), (50000,1000)]` | rounded_cents 0；payable_cents 0；封顶生效 否 |
| C07 | 封顶为负：拒绝 | `gross=20000, cap=-1, tiers=[(0,500), (10000,800), (50000,1000)]` | 抛 CommissionError |
| C08 | 金额 0、封顶 0 | `gross=0, cap=0, tiers=[(0,500), (10000,800), (50000,1000)]` | rounded_cents 0；payable_cents 0；封顶生效 否 |
| C09 | 先取整再封顶：1.5 分取整 2 分、封顶 1 分 | `gross=3, cap=1, tiers=[(0,5000)]` | rounded_cents 2；payable_cents 1；封顶生效 是 |

## ⑤ 折扣与押金（14 条）

折扣正好等于档位上限、净额超出全部档位

| 用例 | 场景 | 输入 | 期望输出 |
| --- | --- | --- | --- |
| D01 | 无折扣：净额等于回款 | `gross=20000, discount=0, tiers=[(0,500), (10000,800), (50000,1000)]` | net_cents 20000；payable_cents 1300 |
| D02 | 折扣后净额正好等于档位上限（10000） | `gross=20000, discount=10000, tiers=[(0,500), (10000,800), (50000,1000)]` | net_cents 10000；精确 500/1 分；payable_cents 500；分段 10000@500bp |
| D03 | 折扣后净额越过档位上限 1 分（10001） | `gross=20001, discount=10000, tiers=[(0,500), (10000,800), (50000,1000)]` | net_cents 10001；精确 12502/25 分；payable_cents 500；分段 10000@500bp+1@800bp |
| D04 | 折扣等于回款：净额 0 | `gross=15000, discount=15000, tiers=[(0,500), (10000,800), (50000,1000)]` | net_cents 0；payable_cents 0；分段  |
| D05 | 折扣大于回款：拒绝 | `gross=10000, discount=10001, tiers=[(0,500), (10000,800), (50000,1000)]` | 抛 CommissionError |
| D06 | 净额超出全部档位（20 万） | `gross=200000, tiers=[(0,500), (10000,800), (50000,1000)]` | net_cents 200000；payable_cents 18700 |
| D07 | 回款全部为押金：不计提 | `gross=15000, deposit=15000, tiers=[(0,500), (10000,800), (50000,1000)]` | net_cents 0；payable_cents 0；分段  |
| D08 | 部分押金（5000）：押金不进基数 | `gross=15000, deposit=5000, tiers=[(0,500), (10000,800), (50000,1000)]` | net_cents 10000；payable_cents 500 |
| D09 | 折扣与押金叠加 | `gross=30000, discount=5000, deposit=5000, tiers=[(0,500), (10000,800), (50000,1000)]` | net_cents 20000；payable_cents 1300 |
| D10 | 折扣为负：拒绝 | `gross=15000, discount=-1, tiers=[(0,500), (10000,800), (50000,1000)]` | 抛 NegativeAmountError |
| D11 | 押金为负：拒绝 | `gross=15000, deposit=-1, tiers=[(0,500), (10000,800), (50000,1000)]` | 抛 NegativeAmountError |
| D12 | 折扣 5001 后净额差 1 分到档位（9999） | `gross=15000, discount=5001, tiers=[(0,500), (10000,800), (50000,1000)]` | net_cents 9999；精确 9999/20 分；payable_cents 500 |
| D13 | 净额只剩 1 分：取整为 0 | `gross=100000, discount=99999, tiers=[(0,500), (10000,800), (50000,1000)]` | net_cents 1；payable_cents 0 |
| D14 | 折扣与押金之和恰好等于回款 | `gross=10000, discount=4000, deposit=6000, tiers=[(0,500), (10000,800), (50000,1000)]` | net_cents 0；payable_cents 0 |

## ⑥ 零与异常（18 条）

基数为 0、全部为押金、负数输入、空阶梯数组

| 用例 | 场景 | 输入 | 期望输出 |
| --- | --- | --- | --- |
| E01 | 基数为 0：不提计、无分段 | `gross=0, tiers=[(0,500), (10000,800), (50000,1000)]` | net_cents 0；rounded_cents 0；payable_cents 0；分段  |
| E02 | 空阶梯数组：拒绝 | `gross=0, tiers=[]` | 抛 EmptyTierError |
| E03 | 第一档起点不是 0：拒绝 | `gross=1000, tiers=[(1000,500)]` | 抛 TierOrderError |
| E04 | 档位起点重复（不严格递增）：拒绝 | `gross=2000, tiers=[(0,500), (0,800)]` | 抛 TierOrderError |
| E05 | 档位起点回退（不递增）：拒绝 | `gross=3000, tiers=[(0,500), (5000,800), (2000,900)]` | 抛 TierOrderError |
| E06 | 费率为负：拒绝 | `gross=1000, tiers=[(0,-1)]` | 抛 CommissionError |
| E07 | 费率超过 10000 万分比：拒绝 | `gross=1000, tiers=[(0,10001)]` | 抛 CommissionError |
| E08 | 负数回款：拒绝 | `gross=-1, tiers=[(0,500), (10000,800), (50000,1000)]` | 抛 NegativeAmountError |
| E09 | 回款传了小数（非整数分）：拒绝 | `gross=99.5, tiers=[(0,500), (10000,800), (50000,1000)]` | 抛 CommissionError |
| E10 | 阶梯传 None：拒绝 | `gross=1000, tiers=None` | 抛 EmptyTierError |
| E11 | 阶梯传非可迭代对象：拒绝 | `gross=1000, tiers=42` | 抛 CommissionError |
| E12 | Tier 对象与字典混用：正常计算 | `gross=1000, tiers=[(0,500), (500,800)]` | 精确 65/1 分；payable_cents 65；分段 500@500bp+500@800bp |
| E13 | 档位字典缺字段：拒绝 | `gross=1000, tiers=[(0,缺)]` | 抛 CommissionError |
| E14 | 档位格式不支持（传字符串）：拒绝 | `gross=1000, tiers=['oops']` | 抛 CommissionError |
| E15 | 封顶传了非整数：拒绝 | `gross=1000, cap=100, tiers=[(0,500), (10000,800), (50000,1000)]` | 抛 CommissionError |
| E16 | 十亿分级别的大额（只走最高档） | `gross=1000000000, tiers=[(0,500), (10000,800), (50000,1000)]` | 精确 99998700/1 分；payable_cents 99998700 |
| E17 | 折扣与押金之和超过回款：拒绝 | `gross=10000, discount=6000, deposit=5000, tiers=[(0,500), (10000,800), (50000,1000)]` | 抛 CommissionError |
| E18 | 档位起点为负：拒绝 | `gross=1000, tiers=[(-1,500)]` | 抛 TierOrderError |

## ⑦ 属性测试（4 条）

| 编号 | 性质 | 断言内容 | 生成策略 |
| --- | --- | --- | --- |
| P1 | 分配守恒 | 任意合法输入下，每人金额之和等于可计提金额（含负数扣回） | total ∈ [-10⁶,10⁶]，权重 1~6 个、取值 0~100 且不全为 0，200 例 |
| P2 | 确定性 | 同一输入重复计算，结果字段级完全相同（含精确分数与分段） | 回款 0~10⁶、折扣 0~3000、封顶 0~5000 或 None、随机阶梯，150 例 |
| P3 | 单调性 | 折扣与封顶固定时，增加回款金额提成不减少 | 回款与增幅各 0~2×10⁵、折扣 0~3000、封顶 0~5000，200 例 |
| P4 | 暴力一致 | 金额 ≤100000 分时，跨档结果与逐分累加的暴力算法一致 | 净额 0~10⁵、随机阶梯（起点递增、费率任意），60 例 |

## 复跑方法

```bash
python -m pip install -r requirements.txt
python -m pytest
python -m coverage run --branch --source=commcalc -m pytest
python -m coverage report -m --fail-under=95
```
