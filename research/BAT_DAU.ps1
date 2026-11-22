$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not (Test-Path -LiteralPath '.env')) {
    $teacherReviewBytes = New-Object byte[] 24
    $teacherReviewRng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $teacherReviewRng.GetBytes($teacherReviewBytes)
    $teacherReviewRng.Dispose()
    $teacherReviewPassword = -join ($teacherReviewBytes | ForEach-Object { $_.ToString('x2') })
    [System.IO.File]::WriteAllText((Join-Path $PSScriptRoot '.env'), "POSTGRES_PASSWORD=$teacherReviewPassword`n")
}
docker compose -p xsentinel_teacher_20261122 up -d --build --wait --wait-timeout 120
if ($LASTEXITCODE -ne 0) { throw 'Docker startup failed. Check Docker Desktop and ports 8000/8501.' }
Write-Host 'Web: http://localhost:8501 | API: http://localhost:8000/docs'
