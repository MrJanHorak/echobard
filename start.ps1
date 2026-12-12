$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$projectPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$fallbackPython = 'D:\development\voiceOverSite\.tools\cuda-benchmark-env\Scripts\python.exe'
$python = $null
if (Test-Path -LiteralPath $projectPython) {
    & $projectPython -c 'import torch; raise SystemExit(0 if torch.cuda.is_available() else 1)' 2>$null
    if ($LASTEXITCODE -eq 0) { $python = $projectPython }
}
if (-not $python -and (Test-Path -LiteralPath $fallbackPython)) {
    $smokeDeps = Join-Path $PSScriptRoot 'cache\smoke-deps'
    if (Test-Path -LiteralPath $smokeDeps) {
        $python = $fallbackPython
        $env:PYTHONPATH = if ($env:PYTHONPATH) { "$smokeDeps;$env:PYTHONPATH" } else { $smokeDeps }
        Write-Host 'Using the existing CUDA environment while the dedicated GPU environment is unavailable.'
    }
}
if (-not $python) {
    throw 'No CUDA-enabled environment was found. Follow the setup and CUDA instructions in README.md.'
}
& $python (Join-Path $PSScriptRoot 'app.py')
