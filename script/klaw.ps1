$ErrorActionPreference = "Stop"

function Update-PathFromEnvironment {
    $machinePath = [System.Environment]::GetEnvironmentVariable("Path", "Machine")
    $userPath = [System.Environment]::GetEnvironmentVariable("Path", "User")
    $paths = @($machinePath, $userPath) | Where-Object { -not [string]::IsNullOrWhiteSpace($_) }
    if ($paths.Count -gt 0) {
        $env:Path = ($paths -join ";")
    }
}

function Get-UvCommand {
    $uvCommand = Get-Command uv -ErrorAction SilentlyContinue
    if ($uvCommand) {
        return $uvCommand.Source
    }

    $wingetCommand = Get-Command winget -ErrorAction SilentlyContinue
    if (-not $wingetCommand) {
        throw "uv를 찾을 수 없고 winget도 사용할 수 없습니다. winget 또는 uv를 먼저 설치하세요."
    }

    & winget install astral-sh.uv --accept-source-agreements --accept-package-agreements
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }

    Update-PathFromEnvironment

    $uvCommand = Get-Command uv -ErrorAction SilentlyContinue
    if ($uvCommand) {
        return $uvCommand.Source
    }

    $candidatePaths = @(
        (Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Links\uv.exe"),
        (Join-Path $env:USERPROFILE ".cargo\bin\uv.exe"),
        (Join-Path $env:USERPROFILE ".local\bin\uv.exe")
    ) | Where-Object { -not [string]::IsNullOrWhiteSpace($_) }

    foreach ($candidate in $candidatePaths) {
        if (Test-Path -LiteralPath $candidate -PathType Leaf) {
            return $candidate
        }
    }

    throw "winget으로 uv를 설치했지만 현재 세션에서 uv.exe를 찾을 수 없습니다. PowerShell을 다시 열고 재시도하세요."
}

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$rootDir = Split-Path -Parent $scriptDir
$projectDir = Join-Path $rootDir "project"
$venvDir = Join-Path $projectDir ".venv"
$uv = Get-UvCommand

if (-not (Test-Path -LiteralPath $venvDir -PathType Container)) {
    Push-Location $projectDir
    try {
        & $uv sync --quiet
        if ($LASTEXITCODE -ne 0) {
            exit $LASTEXITCODE
        }
    }
    finally {
        Pop-Location
    }
}

& $uv run --project $projectDir python -m project.cli.main @args
if ($null -eq $LASTEXITCODE) {
    exit 0
}

exit $LASTEXITCODE
