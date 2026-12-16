<#
.SYNOPSIS
    Build the signed phone app and install it on the phone plugged in, without typing
    the signing password each time.

.DESCRIPTION
    task phone:password  saves the upload key's password once, encrypted with Windows'
                         DPAPI so only this Windows account on this computer can read it
                         (numbergoup-signing.secret in your home folder, never here).
    task phone           builds the release APK for arm64-v8a, signed with
                         numbergoup-upload.jks, and installs it over the app on the phone
                         (adb install -r: the phone's profiles stay).
    task phone KITS=..\..\AlloWorldKits\alloworld-kits
                         the same, with the libraries of alloworld-kits copied from that
                         copy of it instead of the released ones, to try a change to them
                         before it's released (nothing is installed).

    The password goes into this process's environment only, for the build, and is
    cleared afterwards.

    Nothing it starts is left running: the build runs Gradle and Kotlin without their
    daemons (tools/build_android.py), the adb server is stopped again if this started it,
    and anything else of theirs this run started is stopped at the end. Windows Developer Mode must be on (Flutter makes symbolic links),
    or this must run as administrator.
#>
param(
    [switch]$SavePassword,
    [switch]$NoInstall,
    [string]$Python = "python",
    [string]$Kits = ""
)

$ErrorActionPreference = "Stop"
$Started = Get-Date
$KeyStore = Join-Path $env:USERPROFILE "numbergoup-upload.jks"
$Secret = Join-Path $env:USERPROFILE "numbergoup-signing.secret"
$Alias = "upload"
$Keytool = "C:\Program Files\Android\Android Studio\jbr\bin\keytool.exe"
$Adb = Join-Path $env:LOCALAPPDATA "Android\Sdk\platform-tools\adb.exe"
$Apk = Join-Path $PSScriptRoot "..\mobile\build\apk\numbergoup.apk"
$Names = @(
    "FLET_ANDROID_SIGNING_KEY_STORE",
    "FLET_ANDROID_SIGNING_KEY_ALIAS",
    "FLET_ANDROID_SIGNING_KEY_STORE_PASSWORD",
    "FLET_ANDROID_SIGNING_KEY_PASSWORD"
)

function Test-KeyPassword {
    # keytool reads the password from the environment, so it never shows in a command line.
    param([string]$Password)
    $env:NGU_CHECK_STOREPASS = $Password
    try {
        & $Keytool -list -keystore $KeyStore -alias $Alias -storepass:env NGU_CHECK_STOREPASS *> $null
        return $LASTEXITCODE -eq 0
    } finally {
        Remove-Item Env:NGU_CHECK_STOREPASS -ErrorAction SilentlyContinue
    }
}

function Test-CanSymlink {
    $admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
    ).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    $key = "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\AppModelUnlock"
    $developer = (Get-ItemProperty $key -ErrorAction SilentlyContinue).AllowDevelopmentWithoutDevLicense -eq 1
    return $admin -or $developer
}

function Test-AdbServer {
    # adb's server listens on port 5037 while it runs.
    return [bool](Get-NetTCPConnection -LocalPort 5037 -State Listen -ErrorAction SilentlyContinue)
}

function Stop-Leftovers {
    # A daemon this run started (Gradle's, Kotlin's, adb's server) and that is still
    # running: never one that was running before it began.
    Get-CimInstance Win32_Process -Filter "Name='java.exe' OR Name='javaw.exe' OR Name='adb.exe'" |
        Where-Object { $_.CreationDate -ge $Started -and
                       "$($_.CommandLine)" -match 'GradleDaemon|KotlinCompileDaemon|fork-server' } |
        ForEach-Object {
            Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
            Write-Host "Stopped $($_.Name) ($($_.ProcessId)): this build started it."
        }
}

if (-not (Test-Path $KeyStore)) { throw "There's no upload key at $KeyStore." }

if ($SavePassword) {
    $first = Read-Host "Upload key password" -AsSecureString
    $again = Read-Host "Same password again" -AsSecureString
    $plain = [Net.NetworkCredential]::new("", $first).Password
    if ($plain -ne [Net.NetworkCredential]::new("", $again).Password) { throw "The passwords don't match." }
    if (-not (Test-KeyPassword $plain)) { throw "That password doesn't open $KeyStore." }
    ConvertFrom-SecureString $first | Set-Content -Path $Secret -Encoding ascii
    Write-Host "Saved, encrypted for this Windows account only: $Secret"
    exit 0
}

if (-not (Test-Path $Secret)) { throw "No saved password yet: run task phone:password first." }
if (-not (Test-CanSymlink)) {
    throw "Turn on Developer Mode (Settings > System > For developers), or run this as administrator: Flutter makes symbolic links."
}
$password = [Net.NetworkCredential]::new("", (Get-Content $Secret | ConvertTo-SecureString)).Password
$env:FLET_ANDROID_SIGNING_KEY_STORE = $KeyStore
$env:FLET_ANDROID_SIGNING_KEY_ALIAS = $Alias
$env:FLET_ANDROID_SIGNING_KEY_STORE_PASSWORD = $password
$env:FLET_ANDROID_SIGNING_KEY_PASSWORD = $password
$code = 0
try {
    try {
        $build = @((Join-Path $PSScriptRoot "build_android.py"), "--release", "arm64-v8a")
        if ($Kits) { $build += "--kits=$((Resolve-Path $Kits).Path)" }
        & $Python @build
        $code = $LASTEXITCODE
    } finally {
        foreach ($name in $Names) { Remove-Item "Env:$name" -ErrorAction SilentlyContinue }
    }
    if ($code -eq 0 -and -not $NoInstall) {
        $adbWasRunning = Test-AdbServer
        & $Adb install -r $Apk
        $code = $LASTEXITCODE
        if (-not $adbWasRunning) { & $Adb kill-server }
    }
} finally {
    Stop-Leftovers
}
exit $code
