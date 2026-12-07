#requires -Version 5.1
# Read-only monitor. Ctrl+C stops this monitor, not research workers.
param(
    [switch]$Once,
    [ValidateRange(2,3600)][int]$IntervalSeconds = 10
)
$projectRoot = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$studyRoot = Join-Path $projectRoot 'outputs\jstis_self_service_2026_11_26\independent_completion'
if (-not (Test-Path -LiteralPath $studyRoot)) {
    throw "Study directory not found: $studyRoot"
}
do {
    if (-not $Once) { Clear-Host }
    Write-Output ("Updated: " + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))
    Write-Output 'Ctrl+C stops the monitor only.'
    $filterFiles = @(Get-ChildItem -LiteralPath (Join-Path $studyRoot 'filters') -Recurse -File -Filter 'RESULT.json' -ErrorAction SilentlyContinue)
    $scoreFiles = @(Get-ChildItem -LiteralPath (Join-Path $studyRoot 'evaluations') -Recurse -File -Filter 'RESULTS.json' -ErrorAction SilentlyContinue)
    $filtersDone = $filterFiles.Count
    $scoresDone = $scoreFiles.Count
    Write-Output ("`nFILTER: {0}/120 | {1:N1}% | remaining: {2}" -f $filtersDone, (100.0*$filtersDone/120), (120-$filtersDone))
    Write-Output ("FINAL : {0}/160 | {1:N1}% | remaining: {2}" -f $scoresDone, (100.0*$scoresDone/160), (160-$scoresDone))
    $auditPath = Join-Path $studyRoot 'audit_final_v1\AUDIT.json'
    if (Test-Path -LiteralPath $auditPath) {
        try {
            $audit = [IO.File]::ReadAllText($auditPath) | ConvertFrom-Json -ErrorAction Stop
            Write-Output ("AUDIT : " + $audit.status)
        } catch { Write-Output 'AUDIT : report being updated' }
    } else { Write-Output 'AUDIT : not available yet' }
    $lastScore = $scoreFiles | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if ($lastScore) {
        $relativeScore = $lastScore.DirectoryName.Substring((Join-Path $studyRoot 'evaluations').Length).TrimStart('\')
        Write-Output ("Last completed Final: " + $relativeScore)
        Write-Output ("Saved at: " + $lastScore.LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss'))
    }
    Write-Output 'Counts above are saved results; they do not by themselves prove a worker is alive.'
    Write-Output 'STATUS snapshots below may lag actual progress; use the counts and latest log.'
    foreach ($name in @('MATRIX_STATUS.json','FILTER_STATUS.json','EVALUATION_STATUS.json')) {
        $file = Join-Path $studyRoot $name
        Write-Output ("`n=== " + $name + ' ===')
        if (Test-Path -LiteralPath $file) {
            try {
                $raw = [IO.File]::ReadAllText($file, [Text.Encoding]::UTF8)
                $state = $raw | ConvertFrom-Json -ErrorAction Stop
                Write-Output $raw
            } catch { Write-Output 'Status is being updated; retrying on next refresh.' }
        } else { Write-Output 'Not created yet.' }
    }
    $attackRoot = Join-Path $studyRoot 'attacks'
    $completed = @(Get-ChildItem -LiteralPath $attackRoot -Recurse -File -Filter 'result.json' -ErrorAction SilentlyContinue).Count
    Write-Output ("`nCompleted candidate models: " + $completed + ' (budget ceiling: 460)')
    $latest = Get-ChildItem -LiteralPath (Join-Path $studyRoot 'logs') -File -Filter '*.log' -ErrorAction SilentlyContinue |
        Where-Object { $_.Length -gt 0 } | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if ($latest) {
        Write-Output ("`n=== " + $latest.Name + ' | ' + $latest.LastWriteTime + ' ===')
        try { Get-Content -LiteralPath $latest.FullName -Encoding UTF8 -Tail 2 -ErrorAction Stop }
        catch { Write-Output 'Log temporarily unavailable; retrying next refresh.' }
    }
    if (-not $Once) { Start-Sleep -Seconds $IntervalSeconds }
} while (-not $Once)
