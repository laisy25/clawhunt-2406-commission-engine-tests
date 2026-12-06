"""证据一致性：仓库里提交的 evidence 必须真的支持 README 与方案里写的数字。

这三个测试只读文件，不重跑 coverage，因此不会与覆盖率统计互相干扰；
它们的作用是防止「证据被换掉、结论却没变」这类过期交付。
"""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
EVIDENCE = REPO / "evidence"


def test_tests_evidence_shows_green_run() -> None:
    text = (EVIDENCE / "tests.txt").read_text(encoding="utf-8")
    assert re.search(r"\d+ passed in", text), "evidence/tests.txt 里没有 pytest 的 passed 汇总行"
    assert "# exit code: 0" in text, "evidence/tests.txt 记录的命令退出码不是 0"
    assert "FAILED" not in text, "evidence/tests.txt 里出现 FAILED"


def test_coverage_evidence_meets_engine_threshold() -> None:
    """引擎行覆盖率 ≥95%：直接解析 coverage report 的真实输出。"""

    text = (EVIDENCE / "coverage" / "coverage.txt").read_text(encoding="utf-8")
    engine = re.search(r"commcalc[\\/]engine\.py\s+(\d+)\s+(\d+)\s", text)
    assert engine, "coverage.txt 里找不到 engine.py 行"
    statements, missed = int(engine.group(1)), int(engine.group(2))
    assert statements > 0
    assert (statements - missed) / statements >= 0.95
    assert missed == 0

    total = re.search(r"TOTAL\s+\d+\s+\d+\s+\d+\s+\d+\s+(\d+)%", text)
    assert total and int(total.group(1)) >= 95

    png = EVIDENCE / "coverage" / "coverage-table.png"
    assert png.exists() and png.stat().st_size > 5000, "缺覆盖率表格图"


def test_ci_record_links_to_successful_actions_run() -> None:
    text = (EVIDENCE / "ci.txt").read_text(encoding="utf-8")
    assert re.search(r"https://github\.com/\S+/actions/runs/\d+", text)
    assert "success" in text
    assert "python -m pytest" in text
