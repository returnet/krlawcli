$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$rootDir = Split-Path -Parent $scriptDir
$projectDir = Join-Path $rootDir "project"
$venvDir = Join-Path $projectDir ".venv"

if (-not (Test-Path -LiteralPath $venvDir -PathType Container)) {
    Push-Location $projectDir
    try {
        & uv sync --quiet
        if ($LASTEXITCODE -ne 0) {
            exit $LASTEXITCODE
        }
    }
    finally {
        Pop-Location
    }
}

& uv run --project $projectDir python -m project.cli.main @args
if ($null -eq $LASTEXITCODE) {
    exit 0
}

exit $LASTEXITCODE
