$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$projectPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $projectPython)) {
    throw 'EchoBard .venv is missing. Follow the Windows setup in README.md.'
}
& $projectPython -c 'import torch, mido, yaml; raise SystemExit(0 if torch.cuda.is_available() else 1)'
if ($LASTEXITCODE -ne 0) {
    throw 'EchoBard needs CUDA PyTorch, mido, and PyYAML in .venv. Follow the Windows setup in README.md.'
}
& $projectPython (Join-Path $PSScriptRoot 'app.py')
