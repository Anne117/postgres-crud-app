# HW8 — SAST-анализ приложений практических работ №3 и №7

Практическая работа №8: статический анализ безопасности (SAST) двух приложений
учебного проекта «склад интернет-магазина» инструментами **Semgrep CE** и **Bandit**.
Все результаты получены реальным запуском на реальном коде; отчёты сканеров сохранены
в исходном виде.

## 1. Что где лежит

```text
hw8/
├── source/
│   ├── hw3/                     исходники HW3 (main@3a1c8c6, каталог src/)
│   │   ├── app.py
│   │   ├── db.py
│   │   ├── logger.py
│   │   └── sqlsafe.py
│   └── hw7/                     исходники HW7 (hw7@1bea747, каталог hw7/)
│       ├── src/webapp.py        Flask-приложение
│       ├── src/templates/*.html шаблоны Jinja
│       ├── config/*.conf        конфиги приложения
│       └── web.env              env-файл веб-приложения
├── scans/
│   ├── semgrep/
│   │   ├── hw3.json  hw3.txt  hw3.log  hw3.parse-errors.txt
│   │   └── hw7.json  hw7.txt  hw7.log  hw7.parse-errors.txt
│   └── bandit/
│       ├── hw3.json  hw3.txt
│       └── hw7.json  hw7.txt
├── reports/
│   ├── report.md                отчёт с таблицами 1–6, сравнением и рекомендациями
│   └── report.pdf               PDF-версия отчёта (27 стр., содержание с номерами страниц)
├── tools/
│   ├── summarize.py             сводка по сохранённым JSON-отчётам (без повторного сканирования)
│   └── make_pdf.py              сборка reports/report.pdf из report.md
├── tool-versions.txt            версии инструментов
├── run-scans.sh                 скрипт повторного запуска всех четырёх сканирований
├── DEMO.md                      сценарий демонстрации/защиты с командами и формулировками
├── demo.ps1                     тот же сценарий для PowerShell (Windows), UTF-8 с BOM
└── README.md                    этот файл
```

`*.json` — машинно-читаемые отчёты, `*.txt` — текстовые отчёты, `*.log` — журнал запуска
Semgrep (содержит число применённых правил, процент разобранных строк и итоговую статистику),
`*.parse-errors.txt` — предупреждения `PartialParsing` (файлы, разобранные Semgrep не полностью).

## 2. Откуда взяты исходники (проверка гипотезы)

Репозиторий: <https://github.com/Anne117/postgres-crud-app>

| Работа | Ветка | Коммит | Каталог | Обоснование |
|---|---|---|---|---|
| HW3 | `main` | `3a1c8c6` | `src/` | `src/` создан коммитом `ab0a052` «Практическое занятие 3…» и с тех пор не менялся (`git diff ab0a052 origin/main -- src` пуст) |
| HW7 | `hw7` | `1bea747` | `hw7/` | коммиты «Задание №7: …», Flask-приложение `hw7/src/webapp.py` |

Репозитории `postgres-app` (HW1) и `postgres-pinger` (HW2, HW6), а также каталоги `hw4/`, `hw5/`
ветки `hw7` к HW3/HW7 не относятся и **не сканировались**.

Выгрузка исходников без изменения содержимого:

```bash
git archive origin/main src | tar -x -C hw8/source/hw3 --strip-components=1
git archive origin/hw7 hw7/src hw7/config hw7/web.env > /tmp/hw7.tar
tar -xf /tmp/hw7.tar -C hw8/source/hw7 --strip-components=1
```

## 3. Установка инструментов

Требуется Python 3.10+ (использован 3.11.16).

```bash
cd hw8
python -m venv .venv
# Windows (git-bash / cmd)
./.venv/Scripts/python.exe -m pip install "semgrep==1.188.0" "bandit==1.9.4"
# Linux / macOS
# ./.venv/bin/python -m pip install "semgrep==1.188.0" "bandit==1.9.4"
```

Версии, зафиксированные при выполнении работы:

| Инструмент | Версия |
|---|---|
| Semgrep CE | 1.188.0 |
| Bandit | 1.9.4 |
| Python | 3.11.16 |

Наборы правил Semgrep подтягиваются из официального Registry при первом запуске
(нужен доступ к сети; сами правила версионируются Semgrep и на момент работы соответствовали
версии 1.188.0).

## 4. Повторный запуск сканирования

Все четыре сканирования одной командой:

```bash
cd hw8
bash run-scans.sh
```

Либо вручную.

`run-scans.sh` запускается с `set -euo pipefail` и проверяет результат каждого сканирования:
коды `0` (находок нет) и `1` (находки есть — это нормальный результат) считаются успехом,
любой другой код или отсутствующий/пустой файл отчёта немедленно останавливают скрипт с
сообщением о неполном комплекте. Так частичный набор отчётов не может быть принят за полный.

Semgrep (для каждой работы — JSON- и текстовый отчёт):

```bash
export SEMGREP_SEND_METRICS=off

./.venv/Scripts/semgrep.exe scan \
  --config p/default --config p/flask --config p/security-audit \
  --metrics=off --json  --output scans/semgrep/hw3.json source/hw3

./.venv/Scripts/semgrep.exe scan \
  --config p/default --config p/flask --config p/security-audit \
  --metrics=off --text  --output scans/semgrep/hw3.txt  source/hw3

./.venv/Scripts/semgrep.exe scan \
  --config p/default --config p/flask --config p/security-audit \
  --metrics=off --json  --output scans/semgrep/hw7.json source/hw7

./.venv/Scripts/semgrep.exe scan \
  --config p/default --config p/flask --config p/security-audit \
  --metrics=off --text  --output scans/semgrep/hw7.txt  source/hw7
```

В Linux/macOS путь к бинарнику — `./.venv/bin/semgrep`.

Bandit:

```bash
./.venv/Scripts/bandit.exe -r source/hw3 -f json -o scans/bandit/hw3.json
./.venv/Scripts/bandit.exe -r source/hw3 -f txt  -o scans/bandit/hw3.txt
./.venv/Scripts/bandit.exe -r source/hw7 -f json -o scans/bandit/hw7.json
./.venv/Scripts/bandit.exe -r source/hw7 -f txt  -o scans/bandit/hw7.txt
```

## 5. Ожидаемый результат (контроль воспроизводимости)

| Сканирование | Находок | Распределение |
|---|---|---|
| Semgrep — HW3 | 1 | ERROR 1 |
| Semgrep — HW7 | 9 | ERROR 6, WARNING 3 |
| Bandit — HW3 | 2 | Medium 1, Low 1 |
| Bandit — HW7 | 2 | Medium 1, Low 1 |

Применено правил: 292 (HW3) и 321 (HW7) — число указано в `scans/semgrep/*.log`.
Объём проанализированного кода Bandit: 1032 строки (HW3), 368 строк (HW7).
Предупреждений `PartialParsing`: 0 (HW3) и 5 (HW7) — см. `scans/semgrep/*.parse-errors.txt`.

Совпадение этих чисел с `scans/*` означает, что сканирование воспроизведено корректно.
Анализ находок, дедупликация, приоритеты и рекомендации — в `reports/report.md`
(таблицы 1–6, разделы 6–7).

## 6. Замечания по воспроизведению

* `--metrics=off` отключает отправку телеметрии Semgrep; внешние сервисы не используются.
* В JSON-отчётах Semgrep поле `extra.lines` содержит `requires login` — ограничение
  бесплатной версии (фрагменты кода в JSON отдаются только после входа в Semgrep App).
  Полные фрагменты кода есть в текстовых отчётах `scans/semgrep/*.txt`.
* Правило `sqlalchemy-execute-raw-query` ориентировано на SQLAlchemy и не моделирует
  `psycopg.sql`, поэтому даёт ложные срабатывания на безопасном идиоме
  `sql.SQL(...).format(sql.Identifier(...))`. Подробный разбор — раздел 5 отчёта.
* **Частичный разбор шаблонов.** Semgrep не поддерживает Jinja-конструкции
  `{% extends %}`/`{% block %}`, поэтому 5 из 7 шаблонов HW7 дали предупреждение
  `PartialParsing` (в журнале `hw7.log` — «Parsed lines: ~98.1%», перечень — в
  `scans/semgrep/hw7.parse-errors.txt`). Для HW3 таких предупреждений нет. Следствие:
  отсутствие находок в шаблоне не означает отсутствия проблемы — POST-форма `form.html`
  правилом CSRF не проверена именно по этой причине (раздел 8 отчёта).
* Исходный код HW3 и HW7 в `source/` — точные копии файлов из git, за одним исключением:
  в `source/hw7/web.env` демонстрационное значение `FLASK_SECRET_KEY` заменено заглушкой
  `__SET_RANDOM_SECRET_IN_ENVIRONMENT__` (секрет не должен храниться в учебной копии).
  Сканирования после замены перезапущены, результаты не изменились (1 / 9 / 2 / 2).
* **Заглушка секрета — ограничение, а не рабочая конфигурация.** Строка непустая, поэтому
  Flask примет её как валидный ключ подписи cookie. Учебную копию с этой заглушкой
  **запускать нельзя**, а демонстрационный ключ из ветки `hw7` нельзя использовать в рабочем
  окружении (если он где-то применялся — сменить на `secrets.token_hex(32)`).
  Код HW7 в этой работе не изменялся, поэтому надёжный вариант — отдельная правка с отказом
  от запуска без секрета:

  ```python
  secret_key = os.getenv("FLASK_SECRET_KEY")
  if not secret_key:
      raise RuntimeError("FLASK_SECRET_KEY must be set")
  app.secret_key = secret_key
  ```
* Сканирование выполнено статически: приложения не запускались, зависимости приложений
  не устанавливались, динамический анализ не проводился.

## 7. Результат работы

* Отчёт с шестью таблицами, сравнительным анализом, рекомендациями и примерами
  безопасного кода: `reports/report.md`.
* Первичные отчёты сканеров: `scans/semgrep/*`, `scans/bandit/*`.
* Сводка по сохранённым отчётам одной командой: `python tools/summarize.py`
  (добавьте `--findings`, чтобы получить перечень находок).
* Сценарий демонстрации работы (команды, ожидаемый вывод, формулировки и ответы
  на вопросы): `DEMO.md`.

## 8. PDF-версия отчёта

`reports/report.pdf` — готовая PDF-версия отчёта: A4, 27 страниц, титульный лист,
содержание с номерами страниц, нумерация «стр. N из M», все шесть таблиц.

Пересборка после правок `reports/report.md`:

```bash
./.venv/Scripts/python.exe -m pip install "markdown==3.10" pypdf reportlab pymupdf
./.venv/Scripts/python.exe tools/make_pdf.py
# при необходимости указать браузер:
# ./.venv/Scripts/python.exe tools/make_pdf.py --browser "C:/Program Files/Google/Chrome/Application/chrome.exe"
```

Как это работает: markdown → HTML (python-markdown, расширения `tables`/`fenced_code`/`toc`) →
печать в PDF через headless Edge/Chrome → второй проход подставляет номера страниц в
содержание → `pypdf` + `reportlab` ставят «стр. N из M» → `pymupdf` сжимает файл
(2.6 МБ → 0.6 МБ). Промежуточный `reports/report.html` в git не попадает.

Требуется установленный Microsoft Edge или Google Chrome; интернет не нужен.
