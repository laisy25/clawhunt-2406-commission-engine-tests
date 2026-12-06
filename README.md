# 提成计算引擎 · 边界测试与属性测试集（S6-COMM-023）

会员空间平台「提成规则表」模块的测试交付物：一个口径明确、可独立运行的提成计算引擎，
加上系统化的边界用例（pytest 参数化）与属性测试（hypothesis），全部使用**虚构金额**。

本仓库只包含计算引擎与其测试，不含任何客户数据、真实企业名或个人信息的字段。

## 交付物

| 交付物 | 位置 | 说明 |
| --- | --- | --- |
| 引擎代码 | `commcalc/engine.py` | 累进阶梯、末尾一次取整、封顶、折扣/押金、尾差分配 |
| 参数化用例 | `tests/test_tier_boundary.py` 等 6 个模块 | 79 条，逐条带用例编号 |
| 属性测试 | `tests/test_properties.py` | 4 条（守恒/确定性/单调性/暴力一致） |
| 测试清单 | `docs/test-catalog.md` | 每条用例的输入与期望输出 |
| 覆盖率报告 | `evidence/coverage/` | `coverage.txt`、`index.html`、`coverage-table.png` |
| 实跑输出 | `evidence/tests.txt` | `python -m pytest` + `coverage report` 原始输出 |

## 目录结构

```
commcalc/engine.py          参考实现（被测对象的默认绑定，167 行语句，行覆盖率 100%）
tests/engine_under_test.py  被测引擎绑定：换客户引擎只改这一个文件
tests/cases.py              用例矩阵：唯一事实来源
tests/support.py            用例执行与断言（区分计算/分配/异常）
tests/test_*.py             6 组边界用例 + 属性测试 + 底层单元测试 + 清单与证据一致性校验
tools/gen_catalog.py        由矩阵生成测试清单
tools/coverage_gate.py      覆盖率门禁：默认测 commcalc，SUT_MODULE 可切到客户引擎
tools/coverage_png.py       把真实 coverage 输出渲染成表格图
tools/make_evidence.py      生成 evidence/tests.txt 与 coverage 报告
docs/test-catalog.md        测试清单（生成物，勿手改）
.github/workflows/ci.yml    GitHub Actions：3.11 / 3.12 双版本跑测 + 覆盖率卡口
```

`tests/test_catalog.py` 与 `tests/test_evidence.py` 是交付物自检：清单过期、证据里的覆盖率不足 95%、
CI 记录链接缺失，都会让测试直接失败。

## 运行与测试

```bash
python -m pip install -r requirements.txt

# 全部用例（79 条参数化 + 4 条属性测试 + 单元/清单/证据校验）
python -m pytest

# 覆盖率门禁（被测引擎模块行覆盖率 ≥95% 才通过；默认测 commcalc）
python tools/coverage_gate.py

# 换成客户引擎后，同一条命令复跑门禁，门槛仍是 95%
# PowerShell: $env:SUT_MODULE="client_commission"; python tools/coverage_gate.py
SUT_MODULE=client_commission python tools/coverage_gate.py

# 等价的原始命令（报告与 HTML 都在 evidence/coverage/ 下）
python -m coverage run --branch --source=commcalc -m pytest
python -m coverage report -m --fail-under=95
python -m coverage html -d evidence/coverage/html
```

本机实测（Python 3.14 / pytest 9.2.0 / hypothesis 6.170.28）：全部通过（148 项，0 失败），
原始输出见 `evidence/tests.txt`；覆盖率如下：

```
Name                   Stmts   Miss Branch BrPart  Cover   Missing
------------------------------------------------------------------
commcalc\__init__.py       2      0      0      0   100%
commcalc\engine.py       167      0     66      0   100%
------------------------------------------------------------------
TOTAL                    169      0     66      0   100%
```

CI 在 Ubuntu + Python 3.11 / 3.12 上跑同一套命令，覆盖率低于 95% 会让流水线失败；
运行链接与结论见 `evidence/ci.txt`。

## 引擎口径（测试断言依据）

| 规则 | 口径 |
| --- | --- |
| 金额/费率 | 金额为整数分，费率为整数万分比（500 = 5.00%），全程不用浮点 |
| 阶梯 | 累进：每档只对 `[起点, 下一档起点)` 的金额计提，起点含本数 |
| 取整 | `Fraction` 累加各段精确值，**末尾一次性** half-up；不逐段取整 |
| 基数 | `净额 = 回款 - 折扣 - 押金`；押金不计提，净额为 0 时提成 0 |
| 封顶 | 先取整再封顶，`payable = min(rounded, cap)`；封顶 0 表示不计提；封顶是上限不是保底 |
| 分配 | 按权重取整，余数按小数部分降序、同余数按序号；负数扣回整体取负，子项之和恒等于待分配金额 |
| 异常 | 负金额 `NegativeAmountError` / 空阶梯 `EmptyTierError` / 档位问题 `TierOrderError` / 其他 `CommissionError` |

## 断言覆盖的边界（与工单 ①~⑦ 对应）

1. **阶梯临界**：累计正好等于档位起点（T01/T02）、差 1 分到档位与跨档（T03/T04/T06/T07）、
   单笔跨越 3 档（T05）、档位起点非整万（T12）、费率随档下降（T10）。
2. **取整**：段金额×费率恰好 0.5 分（R01/R03）、0.49 分（R02）、
   多段只在末尾取整一次与逐段取整的结果对比（R04/R05/R10，差 1~3 分）。
3. **分配尾差**：1 分钱分给 3 人（A01）、按权重（A02/A06/A09）、负数扣回（A03/A04/A13/A14）、
   含 0 权重（A08）、非法权重（A10~A12/A15）。
4. **封顶**：正好达到封顶（C01）、超过 1 分（C02）、封顶为 0（C03）、不封顶（C04）、
   封顶高于提成（C05）、提成为 0 不被保底（C06）。
5. **折扣与押金**：折扣后净额正好等于档位上限（D02）、越过档位 1 分（D03）、
   净额超出全部档位（D06）、全部为押金（D07）、折扣与押金叠加（D09）。
6. **零与异常**：基数为 0（E01）、空阶梯（E02）、档位顺序与起点非法（E03~E05/E18）、
   费率越界（E06/E07）、负数输入（E08/D10/D11）、小数金额（E09）、十亿分大额（E16）。
7. **属性测试**：P1 分配守恒、P2 确定性、P3 回款单调、P4 与逐分累加暴力算法一致（≤100000 分）。

清单逐条列出输入与期望输出：见 [docs/test-catalog.md](docs/test-catalog.md)。

## 与主系统的对接点

本单不交付客户的提成引擎：验收要的是**测试集**，订单也写明「依赖：无（可先用接口桩或 mock）」。
`commcalc/engine.py` 是按验收口径写的参考实现，作用只是给 79 条用例一个可执行对象；
用例的期望值来自口径手算与独立复核（精确分数、分段、暴力累加），不来自这个实现，
因此同一套用例对客户的引擎同样成立。

换成客户现有引擎时只改 `tests/engine_under_test.py` 一个文件，其余用例与断言不动：

```python
# tests/engine_under_test.py
from my_client_engine import compute_commission, compute_per_segment_rounded, allocate, allocate_equal
```

最小接口契约（四个函数）：

| 函数 | 语义 | 用例依赖的返回字段 |
| --- | --- | --- |
| `compute_commission(gross_cents, *, tiers, discount_cents, deposit_cents, cap_cents)` | 算一笔提成 | `net_cents`、`exact_cents`、`rounded_cents`、`payable_cents`、`cap_applied`、`segments` |
| `compute_per_segment_rounded(...)` | 逐段取整的对照口径 | 整数分（R04/R05/R10 用它证明差异） |
| `allocate(total_cents, weights)` | 按权重分尾差 | 整数列表，长度等于权重个数 |
| `allocate_equal(total_cents, people)` | 等分 | 整数列表，长度等于人数 |

客户引擎若只暴露最终金额，适配层可把 `exact_cents`/`segments` 置为 `None`，
对应字段断言会跳过，金额断言与 4 条属性测试仍然全部有效。
异常按 `CommissionError` 家族映射，适配层负责把客户引擎的入参异常转成同名异常。

接入步骤（三步，30 分钟内）：

1. 改 `tests/engine_under_test.py` 的 import，指向客户引擎的四个入口；
2. 若客户引擎的阶梯配置字段名不同，在适配层把 `[{start_cents, rate_bp}]` 映射成它的写法（含 `effective_from`/版本号）；
3. `SUT_MODULE=<客户引擎模块> python tools/coverage_gate.py` 复跑门禁（95%），报告落在 `coverage-html/` 与 `coverage.xml`。

配置接口约定：阶梯为有序数组，每项 `{start_cents: int, rate_bp: int}`，第一步 `start_cents=0`；
规则版本带生效期（`effective_from`），同一 `org_id` 同一时刻只取一个版本。
桩就在 `tests/cases.py`（`T3` 与各组内联档位），没有单独的配置文件，避免与客户配置格式绑死。

属性测试复现：生成策略写在各 `@st.composite` 与 `st.integers/st.lists` 参数里，测试清单的「生成策略」列同步列出；
hypothesis 失败时会把最小反例写进 `.hypothesis/examples/`（已在 `.gitignore`），可用
`python -m pytest --hypothesis-seed=<失败时的 seed>` 复现同一条反例。

再往下接的三处数据来源，接入时替换即可，引擎与测试不用改：

| 对接点 | 现在（本单） | 接入时 |
| --- | --- | --- |
| 阶梯与费率 | 测试矩阵里的虚构档位（如 0/1 万/5 万 → 5%/8%/10%） | 从「提成规则表」版本化配置读出 `[{start_cents, rate_bp}]`，按生效日期选版本 |
| 回款金额、折扣、押金 | 用例里的虚构整数分 | 回款/核销流水按 `org_id`、`site_id` 汇总后传入 `gross_cents`/`discount_cents`/`deposit_cents` |
| 多人分配 | `allocate(total_cents, weights)` 与 `allocate_equal(total_cents, people)` | 权重取业务员分成比例（整数），负数传扣回金额 |

字段命名与平台约定一致（金额全为分、UUID 主键、软删除由上层处理）；本仓库不落库、不发起网络请求，
因此不存在跨环境数据污染，也不会把数据发往境外服务。

## 复现与验证说明

- 测试不依赖数据库、网络或任何外部服务，纯内存计算，`python -m pytest` 秒级完成。
- 属性测试由 hypothesis 生成数据（每条固定 `max_examples`），失败时会自动给出最小反例。
- 覆盖率报告由 `coverage` 真实运行产生；`evidence/coverage/coverage-table.png`
  是把 `coverage report -m` 的真实输出渲染成的表格图（不是手绘示意图），
  原始文本见 `evidence/coverage/coverage.txt`，可点击的 HTML 报告见 `evidence/coverage/html/index.html`。
