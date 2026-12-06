"""生成实跑证据：evidence/tests.txt 与 evidence/coverage/*（UTF-8、LF）。

只调用真实的 pytest / coverage，不伪造任何输出。
"""

from __future__ import annotations

import platform
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
EVIDENCE = REPO / "evidence"
COVERAGE_DIR = EVIDENCE / "coverage"


def run(args: list[str]) -> tuple[int, str]:
    completed = subprocess.run(
        [sys.executable, *args],
        cwd=REPO,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return completed.returncode, (completed.stdout or "") + (completed.stderr or "")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    import pytest
    import hypothesis
    import coverage

    EVIDENCE.mkdir(parents=True, exist_ok=True)
    COVERAGE_DIR.mkdir(parents=True, exist_ok=True)

    pytest_code, pytest_out = run(["-m", "pytest"])
    coverage_code, coverage_out = run(
        ["-m", "coverage", "run", "--branch", "--source=commcalc", "-m", "pytest"]
    )
    report_code, report_out = run(
        ["-m", "coverage", "report", "-m", "--fail-under=95"]
    )
    run(["-m", "coverage", "html", "-d", str(COVERAGE_DIR / "html"), "--title", "commcalc coverage"])
    run(["-m", "coverage", "xml", "-o", str(COVERAGE_DIR / "coverage.xml")])

    header = [
        "# 实跑证据（由 tools/make_evidence.py 生成，命令与输出均为原样）",
        f"# Python {platform.python_version()} / {platform.platform()}",
        f"# pytest {pytest.__version__} / hypothesis {hypothesis.__version__} / coverage {coverage.__version__}",
        "",
        "## 1) python -m pytest",
        f"# exit code: {pytest_code}",
        pytest_out,
        "## 2) python -m coverage run --branch --source=commcalc -m pytest",
        f"# exit code: {coverage_code}",
        coverage_out.strip(),
        "## 3) python -m coverage report -m --fail-under=95",
        f"# exit code: {report_code}",
        report_out.strip(),
        "",
    ]
    write_text(EVIDENCE / "tests.txt", "\n".join(header))
    write_text(COVERAGE_DIR / "coverage.txt", report_out)

    print(f"pytest exit={pytest_code} coverage exit={report_code}")
    print(report_out.strip())
    return 0 if pytest_code == 0 and coverage_code == 0 and report_code == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
