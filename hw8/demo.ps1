<#
.SYNOPSIS
    Демонстрация HW8 (SAST: Semgrep + Bandit) в PowerShell.
.DESCRIPTION
    Прогоняет сценарий защиты по шагам, используя уже установленное окружение
    hw8\.venv и сохранённые отчёты. Артефакты живого прогона складываются в
    hw8\.demo\ (в git не попадает).

    Запуск:
        cd C:\Users\Anya\vscode\hw8
        .\demo.ps1            # быстрая демонстрация (~10 c)
        .\demo.ps1 -Full      # + полный прогон run-scans.sh (~10 c здесь, 2-3 мин на чистой машине)

    Если PowerShell блокирует запуск скриптов:
        powershell -ExecutionPolicy Bypass -File .\demo.ps1
#>
[CmdletBinding()]
param([switch]$Full)

$ErrorActionPreference = 'Continue'
# Чтобы русский текст и рамки Semgrep отображались корректно в консоли PowerShell.
try {
    [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
    $OutputEncoding = [System.Text.Encoding]::UTF8
} catch { }
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

$Py     = Join-Path $Root '.venv\Scripts\python.exe'
$Bandit = Join-Path $Root '.venv\Scripts\bandit.exe'
$Semgrep= Join-Path $Root '.venv\Scripts\semgrep.exe'
$Demo   = Join-Path $Root '.demo'
New-Item -ItemType Directory -Force $Demo | Out-Null

function Step($n, $text) { "`n=== Шаг $n. $text " + ('=' * [Math]::Max(0, 58 - $text.Length)) }
# -Encoding UTF8 обязателен: исходники HW7 и отчёты сканеров сохранены в UTF-8 без BOM,
# а PowerShell 5.1 по умолчанию читает файлы в ANSI и портит кириллицу.
function Show($path, $count) { Get-Content $path -TotalCount $count -Encoding UTF8 }

# --- Шаг 1. Версии -----------------------------------------------------------
Step 1 'Версии инструментов'
& $Semgrep --version
& $Bandit --version | Select-Object -First 2

# --- Шаг 2. Что сканировали --------------------------------------------------
Step 2 'Происхождение кода (HW3 = main, HW7 = ветка hw7)'
$repo = Join-Path (Split-Path -Parent $Root) 'postgres-crud-app'
if (Test-Path $repo) {
    "HW3: " + (& git -C $repo rev-parse --short origin/main)
    "HW7: " + (& git -C $repo rev-parse --short origin/hw7)
    & git -C $repo log --oneline -1 origin/main -- src
} else {
    'Репозиторий postgres-crud-app рядом не найден — показать коммиты из README (раздел 2).'
}

# --- Шаг 3. Bandit HW7 -------------------------------------------------------
Step 3 'Bandit: живое сканирование HW7 (B101, B104)'
$banditOut = Join-Path $Demo 'bandit-hw7.txt'
& $Bandit -r source\hw7 -f txt -o $banditOut 2>$null
"Код возврата Bandit: $LASTEXITCODE (1 = найдены проблемы, это ожидаемо)"
Show $banditOut 12

# --- Шаг 4. Semgrep HW7 ------------------------------------------------------
Step 4 'Semgrep: живое сканирование HW7 (9 находок, 321 правило)'
$semgrepOut = Join-Path $Demo 'semgrep-hw7.txt'
$semgrepLog = Join-Path $Demo 'semgrep-hw7.log'
& $Semgrep scan --config p/default --config p/flask --config p/security-audit `
    --metrics=off --text --output $semgrepOut source\hw7 2>$semgrepLog
"Код возврата Semgrep: $LASTEXITCODE"
Select-String -Path $semgrepLog -Pattern 'Ran \d+ rules' | ForEach-Object { $_.Line }
Show $semgrepOut 14

# --- Шаг 5. Сводка -----------------------------------------------------------
Step 5 'Сводка по четырём сканированиям (tools\summarize.py)'
& $Py tools\summarize.py

# --- Шаг 6. Почему ERROR -> False Positive ----------------------------------
Step 6 'Проверка кода: только Identifiers + параметры (FP для ERROR-правила)'
'--- ident(): белый список + регулярка ---'
Show 'source\hw7\src\webapp.py' 210 | Select-Object -Skip 204
'--- INSERT: sql.Identifier + sql.Placeholder ---'
Show 'source\hw7\src\webapp.py' 379 | Select-Object -Skip 370

# --- Шаг 7. CSRF -------------------------------------------------------------
Step 7 'CSRF: 3 шаблона с POST-формами, 4 маршрута, ни одного токена'
Get-ChildItem source\hw7\src\templates\*.html |
    Select-String -Pattern 'method="post"' |
    ForEach-Object { "$($_.Filename):$($_.LineNumber): $($_.Line.Trim())" }
$csrf = Get-ChildItem source\hw7\src\templates\*.html | Select-String -Pattern 'csrf_token'
if ($csrf) { $csrf } else { 'csrf_token не найден ни в одном шаблоне' }
Select-String -Path source\hw7\src\webapp.py -Pattern 'methods=' |
    ForEach-Object { "$($_.LineNumber): $($_.Line.Trim())" }

# --- Шаг 8. PartialParsing ---------------------------------------------------
Step 8 'Что сканер не разобрал (PartialParsing)'
Show 'scans\semgrep\hw7.parse-errors.txt' 4
Select-String -Path 'scans\semgrep\hw7.log' -Pattern 'Parsed lines' |
    Select-Object -First 1 | ForEach-Object { $_.Line.Trim() }

# --- Шаг 9. Полный прогон ----------------------------------------------------
if ($Full) {
    Step 9 'Полный воспроизводимый прогон (run-scans.sh)'
    $bash = Get-Command bash -ErrorAction SilentlyContinue
    if ($bash) {
        & bash run-scans.sh
        "Код возврата run-scans.sh: $LASTEXITCODE"
    } else {
        'bash не найден. Полный прогон: установите Git for Windows или выполните вручную команды из README, раздел 4.'
    }
}

"`nГотово. Отчёт: reports\report.md (таблицы 5-6, разделы 6.8, 7.1, 7.7, 8)."
"Артефакты живого прогона: .demo\"
