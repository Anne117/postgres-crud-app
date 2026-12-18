#!/usr/bin/env python3
"""Короткая сводка результатов сканеров для GitHub Actions."""
from __future__ import annotations

import json
import os
import sys
from collections import Counter
from pathlib import Path


def add(lines: list[str]) -> None:
    text = "\n".join(lines) + "\n"
    print(text)
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(text)


def sast(reports: Path) -> None:
    lines = ["## SAST", ""]
    bandit_file = reports / "bandit.json"
    if bandit_file.exists():
        data = json.loads(bandit_file.read_text(encoding="utf-8"))
        results = data.get("results", [])
        counts = Counter(r.get("issue_severity", "UNKNOWN") for r in results)
        lines += [
            f"Bandit: **{len(results)}** находок "
            f"(HIGH {counts.get('HIGH', 0)}, MEDIUM {counts.get('MEDIUM', 0)}, LOW {counts.get('LOW', 0)})",
            "",
        ]
        for r in results[:15]:
            lines.append(
                f"- {r.get('issue_severity')} · {r.get('test_id')} · "
                f"`{r.get('filename')}:{r.get('line_number')}` · {r.get('issue_text', '')[:110]}"
            )
    else:
        lines.append("Bandit: отчёт не создан")

    semgrep_file = reports / "semgrep.json"
    if semgrep_file.exists():
        try:
            data = json.loads(semgrep_file.read_text(encoding="utf-8"))
            results = data.get("results", [])
            lines += ["", f"Semgrep: **{len(results)}** находок", ""]
            for r in results[:15]:
                lines.append(
                    f"- {r.get('check_id')} · `{r.get('path')}:{r.get('start', {}).get('line')}`"
                )
        except json.JSONDecodeError:
            lines.append("Semgrep: отчёт не разобран")
    add(lines)


def dast(reports: Path) -> None:
    lines = ["## DAST (Wapiti, аутентифицированный)", ""]
    report = reports / "wapiti-dast.json"
    if not report.exists():
        add(lines + ["Отчёт не создан"])
        return
    data = json.loads(report.read_text(encoding="utf-8"))
    vulns = data.get("vulnerabilities", {})
    total = sum(len(v) for v in vulns.values())
    levels = Counter()
    level_names = {"0": "info", "1": "low", "2": "medium", "3": "high", "4": "critical"}
    for items in vulns.values():
        for item in items:
            levels[level_names.get(str(item.get("level", "?")), str(item.get("level", "?")))] += 1
    lines += [
        f"Найдено: **{total}** · High {levels.get('high', 0)}, "
        f"Medium {levels.get('medium', 0)}, Low {levels.get('low', 0)}, Info {levels.get('info', 0)}",
        "",
    ]
    for name, items in sorted(vulns.items(), key=lambda kv: -len(kv[1])):
        first = items[0] if items else {}
        lines.append(
            f"- **{name}** — {len(items)} · {first.get('level', '?')} · "
            f"`{first.get('method', 'GET')} {first.get('url', '')}`"
        )
    add(lines)


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "sast"
    reports = Path(sys.argv[2] if len(sys.argv) > 2 else "reports")
    reports.mkdir(parents=True, exist_ok=True)
    if mode == "dast":
        dast(reports)
    else:
        sast(reports)
