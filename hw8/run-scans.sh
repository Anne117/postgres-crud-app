#!/usr/bin/env bash
# Повторный запуск всех четырёх сканирований HW8.
# Требует установленных semgrep и bandit (см. README, раздел 3).
# Запускать из каталога hw8:  bash run-scans.sh
#
# Коды возврата сканеров: 0 — находок нет, 1 — находки есть (это НОРМА для
# сканирования с находками), 2 и выше — ошибка запуска/разбора. Поэтому
# ожидаемые ненулевые коды обрабатываются явно, а не через `set -e`.
set -euo pipefail

cd "$(dirname "$0")" || exit 1

BIN=".venv/Scripts"
[ -d "$BIN" ] || BIN=".venv/bin"

SEMGREP="$BIN/semgrep"
BANDIT="$BIN/bandit"
PYTHON_BIN="$BIN/python"
[ -x "$SEMGREP" ] || SEMGREP="$BIN/semgrep.exe"
[ -x "$BANDIT" ] || BANDIT="$BIN/bandit.exe"
[ -x "$PYTHON_BIN" ] || PYTHON_BIN="$BIN/python.exe"

if [ ! -x "$SEMGREP" ] || [ ! -x "$BANDIT" ]; then
  echo "semgrep/bandit не найдены в .venv — установите их (README, раздел 3)" >&2
  exit 1
fi

export SEMGREP_SEND_METRICS=off
RULES=(--config p/default --config p/flask --config p/security-audit --metrics=off)

fail() {
  echo "ОШИБКА: $*" >&2
  echo "Комплект отчётов неполный — не используйте результаты этого запуска." >&2
  exit 1
}

# run_checked <allowlist> <outfile> <cmd...>
#   allowlist — коды возврата, допустимые для успешного сканирования.
run_checked() {
  local allowed="$1" out="$2"
  shift 2
  local rc=0
  "$@" || rc=$?
  case " $allowed " in
    *" $rc "*) ;;
    *) fail "'$*' завершился с кодом $rc (ожидались: $allowed)" ;;
  esac
  [ -s "$out" ] || fail "отчёт не создан или пуст: $out"
}

for app in hw3 hw7; do
  echo "== semgrep: $app =="
  run_checked "0 1" "scans/semgrep/$app.json" \
    "$SEMGREP" scan "${RULES[@]}" --json --output "scans/semgrep/$app.json" "source/$app" \
    2>>"scans/semgrep/$app.log"
  run_checked "0 1" "scans/semgrep/$app.txt" \
    "$SEMGREP" scan "${RULES[@]}" --text --output "scans/semgrep/$app.txt" "source/$app" \
    2>>"scans/semgrep/$app.log"

  echo "== bandit: $app =="
  run_checked "0 1" "scans/bandit/$app.json" \
    "$BANDIT" -r "source/$app" -f json -o "scans/bandit/$app.json"
  run_checked "0 1" "scans/bandit/$app.txt" \
    "$BANDIT" -r "source/$app" -f txt -o "scans/bandit/$app.txt"

  # Журнал частичного разбора файлов (PartialParsing) — из JSON-отчёта Semgrep.
  "$PYTHON_BIN" - "$app" <<'PY'
import json, sys
app = sys.argv[1]
d = json.load(open(f"scans/semgrep/{app}.json", encoding="utf-8"))
errs = d.get("errors", [])
with open(f"scans/semgrep/{app}.parse-errors.txt", "w", encoding="utf-8") as fh:
    fh.write(f"Semgrep {d.get('version', '')}: partial parse warnings for {app}\n")
    fh.write(f"total: {len(errs)}\n\n")
    for e in errs:
        msg = " ".join(str(e.get("message", "")).split())
        fh.write(f"[{e.get('level')}] {e.get('path')}: {msg}\n")
print(f"  partial-parse warnings: {len(errs)}")
PY
done

echo
echo "Итог (Semgrep):"
for app in hw3 hw7; do
  line=$(grep -E "Ran [0-9]+ rules" "scans/semgrep/$app.log" | tail -1 || true)
  echo "  $app: ${line:-строка о числе правил не найдена}"
done
echo "Итог (Bandit):"
for app in hw3 hw7; do
  "$PYTHON_BIN" - "$app" <<'PY'
import json, sys
app = sys.argv[1]
d = json.load(open(f"scans/bandit/{app}.json", encoding="utf-8"))
sev = d["metrics"]["_totals"]
print(f"  {app}: {len(d['results'])} находок "
      f"(High {sev['SEVERITY.HIGH']}, Medium {sev['SEVERITY.MEDIUM']}, Low {sev['SEVERITY.LOW']})")
PY
done
