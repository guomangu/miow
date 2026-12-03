param()
$ErrorActionPreference = "Stop"

if ($args.Count -gt 0) {
    Write-Error "[stop.ps1] Aucune option requise : lancez simplement .\stop.ps1"
    exit 1
}

$FactoryDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BashPath = "$env:ProgramFiles\Git\bin\bash.exe"
if (-not (Test-Path $BashPath)) { $BashPath = "bash.exe" }

if (Get-Command $BashPath -ErrorAction SilentlyContinue) {
    $UnixDir = (& $BashPath -lc "cygpath -u '$($FactoryDir -replace '\\','/')'").Trim()
    & $BashPath -lc "cd '$UnixDir' && ./stop.sh"
    exit $LASTEXITCODE
}

if (Get-Command wsl.exe -ErrorAction SilentlyContinue) {
    $WslDir = (& wsl.exe wslpath -a "$FactoryDir").Trim()
    & wsl.exe bash -lc "cd '$WslDir' && ./stop.sh"
    exit $LASTEXITCODE
}

throw "Git Bash ou WSL2 requis pour executer stop.sh sous Windows."
