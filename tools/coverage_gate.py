"""覆盖率门禁：对「被测引擎模块」跑覆盖率，低于 95% 直接失败。

默认被测模块是本仓库的参考实现 `commcalc`；换成客户引擎时不用改代码，只改环境变量：

```bash
SUT_MODULE=client_commission python tools/coverage_gate.py
# Windows PowerShell: $env:SUT_MODULE="client_commission"; python tools/coverage_gate.py
```

这样验收项「引擎模块行覆盖率 ≥95%」在客户引擎接入当天可以用同一条命令复跑，
而不是只在参考实现上成立。门禁数字来自 coverage 的真实输出，不做任何换算。
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DEFAULT_MODULE = "commcalc"
THRESHOLD = 95


def run(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, *args],
        cwd=REPO,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def main() -> int:
    module = os.environ.get("SUT_MODULE", DEFAULT_MODULE).strip() or DEFAULT_MODULE
    print(f"被测引擎模块：{module}（门禁：行覆盖率 ≥{THRESHOLD}%）")

    measured = run(["-m", "coverage", "run", "--branch", f"--source={module}", "-m", "pytest"])
    if measured.returncode != 0:
        sys.stderr.write(measured.stdout + measured.stderr)
        print("❌ 测试未通过，覆盖率门禁不成立")
        return measured.returncode

    report = run(
        ["-m", "coverage", "report", "-m", f"--fail-under={THRESHOLD}"]
    )
    print(report.stdout.strip())
    if report.returncode != 0:
        sys.stderr.write(report.stderr)
        print(f"❌ 覆盖率未达 {THRESHOLD}%，流水线应失败")
        return report.returncode

    run(["-m", "coverage", "html", "-d", "coverage-html"])
    run(["-m", "coverage", "xml", "-o", "coverage.xml"])
    print(f"✅ {module} 行覆盖率门禁通过（≥{THRESHOLD}%），HTML 报告在 coverage-html/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
