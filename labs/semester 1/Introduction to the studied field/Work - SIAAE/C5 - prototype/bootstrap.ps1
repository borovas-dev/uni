# One-line installer for Windows (PowerShell):
#   irm "https://raw.githubusercontent.com/borovas-dev/uni/master/labs/semester%201/Introduction%20to%20the%20studied%20field/Work%20-%20SIAAE/C5%20-%20prototype/bootstrap.ps1" | iex
# Downloads the latest C5 prototype to %USERPROFILE%\siaae-c5 (override with $env:C5_HOME), keeps your data\ on
# update, and runs install.bat. Requires Python >= 3.10 (https://www.python.org/downloads/, tick "Add to PATH").
$ErrorActionPreference = 'Stop'
$Repo = 'borovas-dev/uni'
$Branch = if ($env:C5_BRANCH) { $env:C5_BRANCH } else { 'master' }
$SubDir = 'labs\semester 1\Introduction to the studied field\Work - SIAAE\C5 - prototype'
$Target = if ($env:C5_HOME) { $env:C5_HOME } else { Join-Path $HOME 'siaae-c5' }
$Tmp = Join-Path ([IO.Path]::GetTempPath()) ("c5_" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $Tmp | Out-Null
try {
    Write-Host ">> Downloading C5 prototype ($Repo@$Branch) ..."
    $Zip = Join-Path $Tmp 'src.zip'
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest -UseBasicParsing "https://codeload.github.com/$Repo/zip/refs/heads/$Branch" -OutFile $Zip
    Expand-Archive -Path $Zip -DestinationPath $Tmp -Force
    $Top = Get-ChildItem $Tmp -Directory | Select-Object -First 1
    $Src = Join-Path $Top.FullName $SubDir

    New-Item -ItemType Directory -Force -Path $Target | Out-Null
    $Keep = $null
    if (Test-Path (Join-Path $Target 'data')) {
        Write-Host '>> Existing installation found - updating code, keeping your data\ folder.'
        $Keep = Join-Path $Tmp 'keep_data'
        Move-Item (Join-Path $Target 'data') $Keep
    }
    Copy-Item -Path (Join-Path $Src '*') -Destination $Target -Recurse -Force
    if ($Keep) {
        Remove-Item (Join-Path $Target 'data') -Recurse -Force -ErrorAction SilentlyContinue
        Move-Item $Keep (Join-Path $Target 'data')
    }
    & cmd /c "`"$Target\install.bat`""
    if ($LASTEXITCODE -ne 0) { throw "install.bat failed" }
    Write-Host ""
    Write-Host ">> Installed in $Target"
    Write-Host ">> Start the GUI:   & `"$Target\c5.bat`" gui     (or double-click run_gui.bat in that folder)"
} finally {
    Remove-Item $Tmp -Recurse -Force -ErrorAction SilentlyContinue
}
