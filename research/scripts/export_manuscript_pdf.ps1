#requires -Version 5.1
param([Parameter(Mandatory=$true)][string]$Docx,
      [Parameter(Mandatory=$true)][string]$Pdf)
$ErrorActionPreference = 'Stop'
$source = (Resolve-Path -LiteralPath $Docx).Path
$target = [IO.Path]::GetFullPath($Pdf)
if (Test-Path -LiteralPath $target) { throw 'Choose a fresh PDF path.' }
$app = New-Object -ComObject Word.Application
$app.Visible = $false
$app.DisplayAlerts = 0
$app.AutomationSecurity = 3
$doc = $null
try {
    $doc = $app.Documents.Open($source, $false, $true)
    $doc.ExportAsFixedFormat($target, 17)
    $doc.Close(0)
    $doc = $null
    Write-Output $target
} finally {
    if ($null -ne $doc) { $doc.Close(0) }
    $app.Quit()
}
