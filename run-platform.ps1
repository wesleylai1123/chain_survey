$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    $platformPython = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
    if (-not (Test-Path -LiteralPath $platformPython)) {
        python -m venv --system-site-packages .venv
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }
    & $platformPython -c 'import numpy,pandas,scipy,plotly,yaml,jsonschema,rfc3339_validator' 2>$null
    if ($LASTEXITCODE -ne 0) {
        & $platformPython -m pip install -r requirements-platform.txt
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }
    & $platformPython app/main.py @args
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
