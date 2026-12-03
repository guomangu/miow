$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BashCandidates = @(
    "$env:ProgramFiles\Git\bin\bash.exe",
    "$env:LocalAppData\Programs\Git\bin\bash.exe",
    "bash.exe"
)

$BashPath = $null
foreach ($cand in $BashCandidates) {
    if (Get-Command $cand -ErrorAction SilentlyContinue) {
        $BashPath = $cand
        break
    }
}

if (-not $BashPath) {
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        Write-Host "[install.ps1] Installation de Git for Windows (Git Bash)..."
        winget install --id Git.Git --exact --accept-source-agreements --accept-package-agreements --silent
        $BashPath = "$env:ProgramFiles\Git\bin\bash.exe"
    } else {
        throw "Git Bash ou WSL introuvable. Installez Git for Windows : https://git-scm.com/download/win"
    }
}

$UnixRoot = (& $BashPath -lc "cygpath -u '$($RootDir -replace '\\','/')'").Trim()
Write-Host "[install.ps1] Execution de install.sh via $BashPath..."
& $BashPath -lc "cd '$UnixRoot' && ./install.sh"
exit $LASTEXITCODE
