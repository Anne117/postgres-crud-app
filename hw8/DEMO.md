# Демонстрация HW8 — сценарий защиты (~7 минут)

Все команды выполняются из каталога `hw8` в git-bash (Windows) или в bash (Linux/macOS).
Для Linux/macOS путь к инструментам — `.venv/bin/...` вместо `.venv/Scripts/...`.

```bash
cd /c/Users/Anya/vscode/hw8      # Windows git-bash
# cd ~/vscode/hw8                # Linux/macOS
```

Сценарий делится на две части: **быстрая демонстрация** (шаги 1–8, ~3 минуты, живое
сканирование) и **полная воспроизводимость** (шаг 9, `run-scans.sh`).

---

## Если вы работаете в PowerShell (Windows)

`2>/dev/null` и `head` — синтаксис bash. В PowerShell они дают ошибку
`Out-File: Не удалось найти часть пути "C:\dev\null"`. Готовый сценарий уже написан:

```powershell
cd C:\Users\Anya\vscode\hw8
.\demo.ps1            # все шаги 1–8, ~15 с
.\demo.ps1 -Full      # + полный прогон run-scans.sh (шаг 9)
```

Если PowerShell блокирует запуск скриптов:

```powershell
powershell -ExecutionPolicy Bypass -File .\demo.ps1
```

Эквиваленты отдельных шагов на PowerShell:

```powershell
# версии
.\.venv\Scripts\semgrep.exe --version
.\.venv\Scripts\bandit.exe --version

# Bandit по HW7 (код возврата 1 = найдены проблемы, это нормально)
.\.venv\Scripts\bandit.exe -r source\hw7 -f txt 2>$null | Select-Object -First 12
"Bandit exit: $LASTEXITCODE"

# Semgrep по HW7 (9 находок; шапка с рамкой идёт в stdout)
.\.venv\Scripts\semgrep.exe scan --config p/default --config p/flask `
  --config p/security-audit --metrics=off --text source\hw7 2>$null | Select-Object -First 25

# сводка по всем четырём сканированиям
.\.venv\Scripts\python.exe tools\summarize.py

# CSRF: формы и отсутствие токена
Select-String -Path source\hw7\src\templates\*.html -Pattern 'method="post"'
Select-String -Path source\hw7\src\templates\*.html -Pattern 'csrf_token'

# PartialParsing
Get-Content scans\semgrep\hw7.parse-errors.txt -Encoding UTF8 -TotalCount 4

# полный воспроизводимый прогон (bash есть в Git for Windows)
bash run-scans.sh; "run-scans exit: $LASTEXITCODE"
```

Три особенности PowerShell, которые важно помнить:

1. `2>$null` вместо `2>/dev/null`; `Select-Object -First N` вместо `head -N`.
2. PowerShell 5.1 читает UTF-8 **без BOM** как ANSI и портит кириллицу — для файлов
   используйте `Get-Content ... -Encoding UTF8` (в `demo.ps1` это уже учтено).
3. Код возврата нативной программы лежит в `$LASTEXITCODE`; у Bandit `1` означает
   «находки есть», а не ошибку.

`demo.ps1` сохранён в UTF-8 с BOM — иначе PowerShell 5.1 не разберёт русский текст в скрипте.

---

## Шаг 1. Версии инструментов (10 с)

```bash
./.venv/Scripts/semgrep.exe --version
./.venv/Scripts/bandit.exe --version
```

Ожидаемо:

```text
1.188.0
bandit 1.9.4
  python version = 3.11.16 ...
```

**Говорить:** «Semgrep Community Edition 1.188.0 и Bandit 1.9.4 на Python 3.11.16;
версии и наборы правил зафиксированы в `tool-versions.txt`».

---

## Шаг 2. Что именно сканировали (30 с)

```bash
cd ../postgres-crud-app
git rev-parse origin/main origin/hw7
git log --oneline origin/main -- src
cd ../hw8
```

Ожидаемо:

```text
3a1c8c65c65505d2f145c79435b6583d9d76db49      # HW3: main
1bea747c817f8e3e5401f788e749ea288d15229c      # HW7: ветка hw7
ab0a052 Практическое занятие 3: БД склада интернет-магазина, CRUD-приложение, Docker
```

**Говорить:** «HW3 — каталог `src/` из `main`; он не менялся после коммита `ab0a052`
(в истории один коммит), поэтому сканирование `main` эквивалентно коду ПЗ №3.
HW7 — ветка `hw7`, Flask-приложение `hw7/src/webapp.py` и шаблоны. Репозитории HW1/HW2/HW6
и каталоги `hw4/`, `hw5/` не сканировались».

---

## Шаг 3. Живое сканирование Bandit по HW7 (1 с)

```bash
# находки печатаются в stdout
./.venv/Scripts/bandit.exe -r source/hw7 -f txt 2>/dev/null | head -12
# итог по severity
./.venv/Scripts/bandit.exe -r source/hw7 -f txt 2>/dev/null | tail -8
```

Ожидаемо: две находки (`B101 assert_used` — строка 112, `B104 hardcoded_bind_all_interfaces` —
строка 453) и итог:

```text
Total issues (by severity):
    Low: 1
    Medium: 1
    High: 0
```

**Говорить:** «Bandit силён в Python-специфичных плагинах: `assert` в production-коде и
привязка встроенного сервера ко всем интерфейсам. Это ровно те две вещи, которые Semgrep
на этом коде не отметил (кроме дублирующего правила про `app.run`)».

---

## Шаг 4. Живое сканирование Semgrep по HW7 (5 с)

```bash
# находки (stdout)
./.venv/Scripts/semgrep.exe scan \
  --config p/default --config p/flask --config p/security-audit \
  --metrics=off --text source/hw7 2>/dev/null | head -25

# число правил и файлов (эта строка идёт в stderr)
./.venv/Scripts/semgrep.exe scan \
  --config p/default --config p/flask --config p/security-audit \
  --metrics=off --text source/hw7 2>&1 >/dev/null | grep -E "Ran [0-9]+ rules"
```

Ожидаемо:

```text
│ 9 Code Findings │
    source\hw7\src\templates\base.html
    ❯❱ python.django.security.django-no-csrf-token...
          330┆ <form method="post" action="{{ url_for('logout') }}" ...>
...
Ran 321 rules on 11 files: 9 findings.
```

**Говорить:** «321 правило, 11 файлов, 9 находок: 6 ERROR про динамическую сборку SQL и
3 WARNING — два CSRF и `app.run(host="0.0.0.0")`. Полные отчёты лежат в `scans/semgrep/`».

> Не используйте `/tmp` в командах для `semgrep.exe`/`bandit.exe`: это нативные Windows-программы,
> они не понимают MSYS-пути и создадут файл по другому адресу. Поэтому в сценарии вывод идёт
> в stdout (`| head`), а отчёты пишутся в `scans/` скриптом.

---

## Шаг 5. Сводка по всем четырём сканированиям (5 с)

```bash
./.venv/Scripts/python.exe tools/summarize.py
```

Ожидаемо:

```text
инструмент | работа|  находок| распределение
semgrep    | hw3   |        1| ERROR 1; PartialParsing: 0
semgrep    | hw7   |        9| ERROR 6, WARNING 3; PartialParsing: 5
bandit     | hw3   |        2| LOW 1, MEDIUM 1
bandit     | hw7   |        2| LOW 1, MEDIUM 1
Всего «сырых» находок: 14 (semgrep 10, bandit 4)
Совпадений инструментов (тот же файл, ±2 строки): 2
```

**Говорить:** «14 «сырых» находок: 10 у Semgrep и 4 у Bandit. Совпали только две
(`app.py:441–442` в HW3 и `webapp.py:453` в HW7) — инструменты почти не дублируют друг друга».

---

## Шаг 6. Почему шесть ERROR стали ложными срабатываниями (1 мин)

```bash
sed -n '205,210p' source/hw7/src/webapp.py   # ident(): белый список + регулярка
sed -n '371,379p' source/hw7/src/webapp.py   # INSERT: Identifier + Placeholder
sed -n '427,436p' source/hw7/src/webapp.py   # UPDATE: те же правила
```

Ожидаемо: видно `if value not in allowed or not IDENT_RE.match(value): abort(400)` и
`sql.SQL("... {} ...").format(sql.Identifier(table))`, `sql.Placeholder()`, `cur.execute(query, vals)`.

**Говорить:** «Правило `sqlalchemy-execute-raw-query` срабатывает на любую динамическую
сборку SQL. Здесь подставляются только идентификаторы, проверенные по белому списку `TABLES`
и регулярному выражению, а значения передаются параметрами драйвера. Поэтому severity ERROR —
это оценка потенциальной опасности правила, а False Positive — результат проверки конкретного
кода. Это разные величины, они и разведены по таблицам: severity в таблицах 1–4, приоритет
в таблицах 5–6».

---

## Шаг 7. CSRF: одна проблема, четыре сценария (40 с)

```bash
grep -rn 'method="post"' source/hw7/src/templates/
grep -rn 'csrf_token'   source/hw7/src/templates/ || echo "csrf_token не найден ни в одном шаблоне"
grep -n  'methods='     source/hw7/src/webapp.py
```

Ожидаемо: три формы (`base.html:330`, `form.html:11`, `login.html:25`), ноль упоминаний
`csrf_token`, маршруты `/login`, `/add/<table>`, `/edit/<table>/<id>` (плюс POST-only `/logout`).

**Говорить:** «Токена нет ни в одном шаблоне: три формы покрывают четыре POST-маршрута —
вход, выход, добавление и редактирование. Сканер увидел только две формы: `form.html`
не разобран полностью (`PartialParsing`), это ограничение инструмента, а не отсутствие
проблемы. Это один класс уязвимости CWE-352, а не четыре независимые уязвимости, и
исправляется одной мерой».

---

## Шаг 8. PartialParsing — что сканер не проверил (20 с)

```bash
cat scans/semgrep/hw7.parse-errors.txt
grep -n "Parsed lines" scans/semgrep/hw7.log | head -1
```

Ожидаемо: `total: 5` и пять шаблонов (`form.html`, `index.html`, `login.html`, `table.html`,
`tables.html`); в журнале — `Parsed lines: ~98.1%`.

**Говорить:** «Semgrep не поддерживает Jinja-конструкции `{% extends %}`/`{% block %}`,
поэтому 5 из 7 шаблонов разобраны частично. Мы это не скрываем, а фиксируем отдельным
журналом: «чистый» шаблон в таблице 3 не означает проверенный».

---

## Шаг 9. Полный воспроизводимый прогон (10 с здесь, 2–3 мин на чистой машине)

```bash
bash run-scans.sh; echo "код возврата: $?"
```

Ожидаемо: строки `partial-parse warnings: 0` и `5`, итоги `1 / 9 / 2 / 2`, `код возврата: 0`.

**Говорить:** «Скрипт запускается с `set -euo pipefail` и проверяет каждый шаг: коды 0 и 1
допустимы (Bandit возвращает 1, когда есть находки — это нормальный результат), любой другой
код или пустой отчёт останавливают прогон с сообщением, что комплект неполный. Так нельзя
случайно принять частичный набор отчётов за полный».

---

## Шаг 10. Отчёт (30 с)

Открыть `reports/report.md` и показать по порядку:

1. раздел 2 — откуда взяты исходники (коммиты HW3/HW7);
2. таблицы 5 и 6 — сводные результаты с приоритетами (`High` → ... → `False Positive`);
3. раздел 6.8 — сравнение HW3 и HW7 и вывод;
4. раздел 7.1 и 7.7 — рекомендации с кодом;
5. раздел 8 — ограничения;
6. при необходимости — PDF: `Invoke-Item reports\report.pdf` (или `start reports\report.pdf`).

```bash
less reports/report.md      # или открыть в редакторе
```

---

## Готовые формулировки (что говорить по существу)

1. «Сканировались два разных приложения одним и тем же набором правил: 292 правила на HW3
   и 321 на HW7 — разница из-за HTML-шаблонов, для которых подключаются дополнительные правила».
2. «14 «сырых» находок, после дедупликации — 12 уникальных: HW3 — 2, HW7 — 10».
3. «Подтверждённых уязвимостей три, и все в HW7: отсутствие CSRF-защиты (один класс в двух
   отмеченных формах) и запуск на `0.0.0.0`. В HW3 уязвимостей не подтверждено».
4. «Отдельно, вне результатов SAST, ручной проверкой найдено ещё 5 проблем: открытый
   редирект, пароль БД в памяти, текст ошибки СУБД в ответе, демонстрационный ключ в
   репозитории, необработанный `int(page)`. Итого 3 + 5 = 8, все в HW7».
5. «Ложных срабатываний 8 из 12 — 67 %, из них 7 даёт одно правило про динамическую сборку
   SQL. Это типичная проблема правила, ориентированного на SQLAlchemy».
6. «Количество замечаний при переходе к HW7 выросло, но подтверждённых уязвимостей стало
   больше только за счёт одного нового класса — CSRF, который появился вместе с веб-интерфейсом.
   Утверждение «сложнее — значит уязвимее» данными не подтверждается».

---

## Вероятные вопросы и короткие ответы

| Вопрос | Ответ |
|---|---|
| Почему 6 находок ERROR вдруг ложные? | Severity — оценка правила, приоритет — результат проверки кода (раздел 3.3). В SQL подставляются только проверенные идентификаторы, значения — параметрами. |
| Сколько всего уязвимостей? | 3 подтверждённых SAST + 5 ручных = 8, все в HW7; CSRF — один класс в четырёх POST-сценариях. |
| Почему в HW3 нет проблем? | Консольное приложение без HTTP: нет CSRF и сетевого сокета; SQL собирается через белые списки и `sql.Literal`, ошибки фильтруются в `logger.db_error_text`. |
| Почему HW3 «чище» HW7 — это же один код? | SQL-слой в HW7 тот же; новые замечания дали шаблоны, сессии и сетевой запуск. |
| Что инструменты не увидели? | Открытый редирект, утечку текста ошибок, секрет в репозитории, пароль в памяти — классы, для которых нет правил (раздел 7.6). |
| Как проверяющий повторит результат? | `README.md` раздел 4: venv + два `pip install` + `bash run-scans.sh`; ожидаемые числа — раздел 5. |
| Почему отчёт не «отписка»? | Первичные отчёты в `scans/`, ручная верификация каждой находки, дедупликация, обоснование ложных срабатываний, ограничения инструментов. |

---

## План Б, если что-то не работает на защите

| Ситуация | Что делать |
|---|---|
| Нет сети (Semgrep Registry недоступен) | Правила кэшируются после первого запуска; если кэша нет — показать сохранённые отчёты `scans/semgrep/*.txt`, они первичны и содержат полные фрагменты кода. |
| Semgrep не запускается | Показать Bandit вживую + `scans/semgrep/*.txt` и `tools/summarize.py` (работает на сохранённых JSON). |
| Сломалось виртуальное окружение | `python -m venv .venv && ./.venv/Scripts/python.exe -m pip install "semgrep==1.188.0" "bandit==1.9.4"` (раздел 3 README). |
| Один скан упал в `run-scans.sh` | Скрипт остановится и скажет «Комплект отчётов неполный» — это ожидаемое поведение, показать его как защиту от неполных данных. |

---

## Демонстрация с нуля на другой машине (если проверяют не у вас)

```bash
git clone --branch hw8 https://github.com/Anne117/postgres-crud-app.git
cd postgres-crud-app/hw8
python -m venv .venv
./.venv/Scripts/python.exe -m pip install "semgrep==1.188.0" "bandit==1.9.4"   # Windows
# ./.venv/bin/python -m pip install "semgrep==1.188.0" "bandit==1.9.4"          # Linux/macOS
bash run-scans.sh
./.venv/Scripts/python.exe tools/summarize.py
```

Ожидаемый результат — те же `1 / 9 / 2 / 2` находки (см. README, раздел 5).
