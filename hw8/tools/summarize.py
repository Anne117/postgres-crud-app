#!/usr/bin/env python
"""Сводка по четырём отчётам HW8 (semgrep/bandit x hw3/hw7).

Печатает количества находок, распределение по severity сканера, число
предупреждений PartialParsing и совпадения находок двух инструментов.
Использует только сохранённые JSON-отчёты, повторное сканирование не нужно.

    python tools/summarize.py            # только сводка
    python tools/summarize.py --findings # сводка + перечень находок
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
APPS = ("hw3", "hw7")
LINE_TOLERANCE = 2  # Semgrep и Bandit указывают начало конструкции по-разному


def load(tool: str, app: str) -> dict:
    path = ROOT / "scans" / tool / f"{app}.json"
    if not path.is_file():
        raise SystemExit(f"нет отчёта: {path} — сначала выполните run-scans.sh")
    return json.loads(path.read_text(encoding="utf-8"))


def norm(path: str) -> str:
    return path.replace("\\", "/").split("source/")[-1]


def findings(tool: str, app: str) -> list[tuple[str, int, str, str]]:
    """[(файл, строка, id правила, severity)]"""
    data = load(tool, app)
    out = []
    for r in data["results"]:
        if tool == "semgrep":
            out.append((norm(r["path"]), r["start"]["line"],
                        r["check_id"].split(".")[-1], r["extra"]["severity"]))
        else:
            out.append((norm(r["filename"]), r["line_number"],
                        r["test_id"], r["issue_severity"]))
    return out


def overlaps(sem: list[tuple[str, int, str, str]],
             ban: list[tuple[str, int, str, str]]) -> list[str]:
    """Пары находок двух инструментов в одном файле и близких строках."""
    pairs = []
    for b_file, b_line, b_id, _ in ban:
        for s_file, s_line, s_id, _ in sem:
            if s_file == b_file and abs(s_line - b_line) <= LINE_TOLERANCE:
                pairs.append(f"{s_file}: semgrep {s_id}@{s_line} <-> bandit {b_id}@{b_line}")
    return pairs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--findings", action="store_true", help="перечислить находки")
    args = ap.parse_args()

    total = 0
    print(f"{'инструмент':<11}| {'работа':<6}| {'находок':>8}| распределение")
    print("-" * 74)
    for tool in ("semgrep", "bandit"):
        for app in APPS:
            items = findings(tool, app)
            sev = collections.Counter(i[3] for i in items)
            total += len(items)
            dist = ", ".join(f"{k} {v}" for k, v in sorted(sev.items())) or "—"
            extra = ""
            if tool == "semgrep":
                extra = f"; PartialParsing: {len(load(tool, app).get('errors', []))}"
            print(f"{tool:<11}| {app:<6}| {len(items):>8}| {dist}{extra}")
            if args.findings:
                for f, line, rid, s in items:
                    print(f"    {f}:{line:<5} {rid:<32} {s}")
    print("-" * 74)
    sem_hw3, sem_hw7 = findings("semgrep", "hw3"), findings("semgrep", "hw7")
    ban_hw3, ban_hw7 = findings("bandit", "hw3"), findings("bandit", "hw7")
    all_pairs = overlaps(sem_hw3, ban_hw3) + overlaps(sem_hw7, ban_hw7)

    print(f"Всего «сырых» находок: {total} "
          f"(semgrep {len(sem_hw3) + len(sem_hw7)}, bandit {len(ban_hw3) + len(ban_hw7)})")
    print(f"Совпадений инструментов (тот же файл, ±{LINE_TOLERANCE} строки): {len(all_pairs)}")
    for p in all_pairs:
        print(f"    {p}")
    print("Приоритеты, ложные срабатывания и дедупликация — reports/report.md, таблицы 5-6.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
