#!/usr/bin/env bash
# Повторный запуск всех четырёх сканирований HW8.
# Требует установленных semgrep и bandit (см. README, раздел 3).
# Запускать из каталога hw8:  bash run-scans.sh
set -u

cd "$(dirname "$0")" || exit 1

# Путь к бинарникам виртуального окружения (Windows/Linux).
BIN=".venv/Scripts"
[ -d "$BIN" ] || BIN=".venv/bin"

SEMGREP="$BIN/semgrep"
BANDIT="$BIN/bandit"
[ -x "$SEMGREP" ] || SEMGREP="$BIN/semgrep.exe"
[ -x "$BANDIT" ] || BANDIT="$BIN/bandit.exe"

if [ ! -x "$SEMGREP" ] || [ ! -x "$BANDIT" ]; then
  echo "semgrep/bandit не найдены в .venv — установите их (README, раздел 3)" >&2
  exit 1
fi

export SEMGREP_SEND_METRICS=off
RULES="--config p/default --config p/flask --config p/security-audit --metrics=off"

for app in hw3 hw7; do
  echo "== semgrep: $app =="
  "$SEMGREP" scan $RULES --json --output "scans/semgrep/$app.json" "source/$app" 2>"scans/semgrep/$app.log"
  "$SEMGREP" scan $RULES --text --output "scans/semgrep/$app.txt"  "source/$app" 2>>"scans/semgrep/$app.log"
  grep -E "Ran [0-9]+ rules" "scans/semgrep/$app.log" | tail -1

  echo "== bandit: $app =="
  "$BANDIT" -r "source/$app" -f json -o "scans/bandit/$app.json"
  "$BANDIT" -r "source/$app" -f txt  -o "scans/bandit/$app.txt"
done

echo
echo "Итог (Semgrep):"
for app in hw3 hw7; do
  grep -E "Ran [0-9]+ rules" "scans/semgrep/$app.log" | tail -1 | sed "s/^/  $app: /"
done
echo "Итог (Bandit):"
for app in hw3 hw7; do
  python - "$app" <<'PY'
import json, sys
app = sys.argv[1]
d = json.load(open(f"scans/bandit/{app}.json", encoding="utf-8"))
sev = d["metrics"]["_totals"]
print(f"  {app}: {len(d['results'])} находок "
      f"(High {sev['SEVERITY.HIGH']}, Medium {sev['SEVERITY.MEDIUM']}, Low {sev['SEVERITY.LOW']})")
PY
done
