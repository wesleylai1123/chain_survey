$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    python app/main.py @args
    exit $LASTEXITCODE
} finally { Pop-Location }
