param(
    [string]$PythonExe,
    [switch]$CheckOnly
)

$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$projectPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$seed = Join-Path $PSScriptRoot 'vendor\seed-vc'
$renderer = Join-Path $PSScriptRoot 'vendor\openutau-mcp'
$singer = Join-Path $renderer 'bin\Singers\Chiaki'
$voicebank = Join-Path $PSScriptRoot 'models\chiaki-v1.8.1.zip'
$voicebankHash = '3fed3be7766f8f5c87be031fa808f74b7fdfa87a5db5fc3577839dcb84668ef8'

if ($CheckOnly) {
    if (-not (Test-Path -LiteralPath $projectPython)) { throw 'Missing .venv. Run setup.ps1 first.' }
    & $projectPython -c 'import torch, mido, yaml, soundfile; raise SystemExit(0 if torch.cuda.is_available() else 1)'
    if ($LASTEXITCODE -ne 0) { throw 'The project environment is missing CUDA or required Python packages.' }
    foreach ($path in @((Join-Path $seed 'inference.py'), (Join-Path $renderer 'bin\ou-render.exe'), $singer)) {
        if (-not (Test-Path -LiteralPath $path)) { throw "Missing: $path" }
    }
    Write-Host 'EchoBard environment, CUDA, Seed-VC, renderer and singer are ready.'
    exit 0
}

if (-not (Test-Path -LiteralPath $projectPython)) {
    $base = $null
    if ($PythonExe) {
        $base = (Resolve-Path -LiteralPath $PythonExe).Path
    } elseif (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'vendor\python311\python.exe')) {
        $base = Join-Path $PSScriptRoot 'vendor\python311\python.exe'
    } elseif (Get-Command py -ErrorAction SilentlyContinue) {
        $candidate = & py -3.11 -c 'import sys; print(sys.executable)' 2>$null
        if ($LASTEXITCODE -eq 0) { $base = $candidate.Trim() }
    }
    if (-not $base) { throw 'Install Python 3.11 or pass -PythonExe with its python.exe path.' }
    & $base -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Could not create .venv.' }
}

if (-not (Test-Path -LiteralPath (Join-Path $seed 'inference.py'))) {
    New-Item -ItemType Directory -Force (Join-Path $PSScriptRoot 'vendor') | Out-Null
    git clone https://github.com/Plachtaa/seed-vc.git $seed
    if ($LASTEXITCODE -ne 0) { throw 'Could not clone Seed-VC.' }
    git -C $seed checkout 51383efd921027683c89e5348211d93ff12ac2a8
    if ($LASTEXITCODE -ne 0) { throw 'Could not select the tested Seed-VC revision.' }
}

& $projectPython -c 'import torch, torchaudio, torchvision, mido, yaml, soundfile, librosa, transformers'
if ($LASTEXITCODE -ne 0) {
    & $projectPython -m pip install -r (Join-Path $seed 'requirements.txt')
    if ($LASTEXITCODE -ne 0) { throw 'Seed-VC Python requirements failed to install.' }
    & $projectPython -m pip install huggingface-hub==0.28.1 mido==1.3.3
    if ($LASTEXITCODE -ne 0) { throw 'EchoBard Python requirements failed to install.' }
}

& $projectPython -c 'import torch; raise SystemExit(0 if torch.cuda.is_available() else 1)'
if ($LASTEXITCODE -ne 0) {
    $tag = (& $projectPython -c 'import sys; print(f"cp{sys.version_info.major}{sys.version_info.minor}")').Trim()
    $wheel = Get-ChildItem -LiteralPath (Join-Path $PSScriptRoot 'cache') -Filter "torch-2.4.0+cu121-$tag-$tag-win_amd64.whl" -File -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($wheel) {
        & $projectPython -m pip install --force-reinstall --no-deps $wheel.FullName
    } else {
        & $projectPython -m pip install --force-reinstall --no-deps torch==2.4.0 --index-url https://download.pytorch.org/whl/cu121
    }
    if ($LASTEXITCODE -ne 0) { throw 'CUDA PyTorch installation failed.' }
}
& $projectPython -c 'import torch, mido, yaml; raise SystemExit(0 if torch.cuda.is_available() else 1)'
if ($LASTEXITCODE -ne 0) { throw 'CUDA is still unavailable in .venv.' }

$dotnet = Join-Path $PSScriptRoot 'vendor\dotnet10\dotnet.exe'
if (Test-Path -LiteralPath $dotnet) {
    $env:DOTNET_ROOT = Split-Path -Parent $dotnet
} else {
    $command = Get-Command dotnet -ErrorAction SilentlyContinue
    if (-not $command) { throw 'Install the .NET 10 SDK to build the MIDI renderer.' }
    $dotnet = $command.Source
}
if (-not (& $dotnet --list-sdks | Select-String '^10\.')) { throw 'The MIDI renderer requires the .NET 10 SDK.' }

if (-not (Test-Path -LiteralPath (Join-Path $renderer 'src\OuRender.csproj'))) {
    git clone https://github.com/r3coder/openutau-mcp.git $renderer
    if ($LASTEXITCODE -ne 0) { throw 'Could not clone the MIDI renderer.' }
    git -C $renderer checkout 22a1d66ef6102b19f56fb6e190584f72f1341ac1
    if ($LASTEXITCODE -ne 0) { throw 'Could not select the tested renderer revision.' }
}
git -C $renderer submodule update --init --depth 1
if ($LASTEXITCODE -ne 0) { throw 'Could not fetch the OpenUtau source.' }
& $dotnet build (Join-Path $renderer 'src\OuRender.csproj') -c Release -o (Join-Path $renderer 'bin')
if ($LASTEXITCODE -ne 0) { throw 'Could not build the MIDI renderer.' }
Remove-Item -LiteralPath (Join-Path $renderer 'bin\installed.txt') -ErrorAction SilentlyContinue

New-Item -ItemType Directory -Force (Join-Path $PSScriptRoot 'models') | Out-Null
if (-not (Test-Path -LiteralPath $voicebank)) {
    $partial = "$voicebank.part"
    Invoke-WebRequest -Uri 'https://huggingface.co/chiakic/chiaki-diffsinger/resolve/v1.8.1/Chiaki.zip' -OutFile $partial
    if ((Get-FileHash -LiteralPath $partial -Algorithm SHA256).Hash.ToLower() -ne $voicebankHash) {
        throw 'Downloaded CHiAKi voicebank hash differs from the expected release.'
    }
    Move-Item -LiteralPath $partial -Destination $voicebank
}
if ((Get-FileHash -LiteralPath $voicebank -Algorithm SHA256).Hash.ToLower() -ne $voicebankHash) {
    throw 'CHiAKi voicebank hash differs from the expected release.'
}
if (-not (Test-Path -LiteralPath $singer)) {
    Expand-Archive -LiteralPath $voicebank -DestinationPath (Join-Path $renderer 'bin\Singers')
}
Write-Host 'EchoBard setup complete. Run .\start.ps1.'
