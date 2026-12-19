<#
.SYNOPSIS
    Build the desktop app and install it over the copy on this computer, in one step.

.DESCRIPTION
    task desktop   builds the bundle and installer (tools/build_desktop.py), then runs
                   dist\NumberGoUp-<version>-setup.exe quietly over the installed app.
                   Profiles live in %APPDATA%\NumberGoUp, which installing never touches.
                   Number Go Up must be closed first, so nothing is lost mid-change.

    -NoInstall     builds only.
    -Open          starts Number Go Up once it's installed.

    No administrator rights are needed: the installer is per user.
#>
param(
    [switch]$NoInstall,
    [switch]$Open,
    [string]$Python = "python"
)

$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
$Installed = Join-Path $env:LOCALAPPDATA "Programs\Number Go Up\NumberGoUp.exe"

function Get-AppVersion {
    $line = Select-String -Path (Join-Path $Root "pyproject.toml") -Pattern '^version = "(.+)"' |
        Select-Object -First 1
    if (-not $line) { throw "Couldn't read the version from pyproject.toml." }
    return $line.Matches[0].Groups[1].Value
}

if (-not $NoInstall -and (Get-Process -Name "NumberGoUp" -ErrorAction SilentlyContinue)) {
    Write-Host "Number Go Up is open. Close it (your profile saves as it closes), then run this again."
    exit 1
}

$version = Get-AppVersion
Write-Host "Building Number Go Up $version..."
& $Python (Join-Path $Root "tools\build_desktop.py")
if ($LASTEXITCODE -ne 0) { throw "The build failed (exit $LASTEXITCODE)." }

$Setup = Join-Path $Root "dist\NumberGoUp-$version-setup.exe"
if (-not (Test-Path $Setup)) {
    throw "No installer at $Setup. Is Inno Setup installed? (See README, Desktop builds.)"
}
if ($NoInstall) {
    Write-Host "Built $Setup (not installed: -NoInstall)."
    exit 0
}

Write-Host "Installing over the current copy..."
$arguments = @("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-")
# Wait for setup.exe alone (it waits for its own installer process): Start-Process -Wait in
# Windows PowerShell 5.1 waits for every process it started too, and can hang after the
# install is done. Reading Handle first keeps ExitCode readable once it has exited.
$process = Start-Process -FilePath $Setup -ArgumentList $arguments -PassThru
$null = $process.Handle
$process.WaitForExit()
if ($process.ExitCode -ne 0) { throw "The installer stopped with exit code $($process.ExitCode)." }
Write-Host "Installed Number Go Up $version. Your profiles in %APPDATA%\NumberGoUp are untouched."

if ($Open -and (Test-Path $Installed)) {
    Start-Process -FilePath $Installed
}
