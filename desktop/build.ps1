# Build a Windows x64 installer with a private, relocatable Python runtime.
[CmdletBinding()]
param(
    [string] $Python = 'python',
    [string] $Wheelhouse,
    [string] $MakeNsis,
    [switch] $OfflineSetup,
    [switch] $StageOnly,
    [switch] $UseStaged,
    [switch] $ReuseRuntime,
    [switch] $SkipNpmInstall,
    [switch] $SetupOnly
)

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$Generated = Join-Path $PSScriptRoot '.build'
$Program = Join-Path $Generated 'program'
$Runtime = Join-Path $Program 'runtime'
$Application = Join-Path $Program 'app'
$PythonVersion = '3.14.7'
$WebViewVersion = '1.0.4258.31'
$BuildRevision = 0
$Temporary = Join-Path $Generated 'tmp'
New-Item -ItemType Directory -Path $Temporary -Force | Out-Null
$env:TEMP = $env:TMP = $Temporary
$env:PIP_CACHE_DIR = Join-Path $Generated 'pip-cache'

function Invoke-Checked {
    param([string] $Executable, [string[]] $Arguments)
    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "$Executable exited with code $LASTEXITCODE"
    }
}

function Get-BuildFile {
    param([string] $Url, [string] $Target)
    if (Test-Path -LiteralPath $Target) { return }
    $download = "$Target.part"
    Invoke-WebRequest -UseBasicParsing -Uri $Url -OutFile $download
    Move-Item -LiteralPath $download -Destination $Target -Force
}

function Test-MicrosoftSignature {
    param([string] $File)
    $signature = Get-AuthenticodeSignature -LiteralPath $File
    if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch '^CN=Microsoft Corporation,') {
        throw "Unable to verify the Microsoft signature of $File"
    }
}

function Publish-DesktopArtifact {
    param([string] $Staged, [string] $Destination)
    Move-Item -LiteralPath $Staged -Destination $Destination -Force
    $digest = (Get-FileHash -LiteralPath $Destination -Algorithm SHA256).Hash.ToLowerInvariant()
    "$digest  $(Split-Path -Leaf $Destination)" | Set-Content -LiteralPath "$Destination.sha256" -Encoding ascii
    Write-Output $Destination
}

if (-not $UseStaged) {
    Invoke-Checked $Python @('-c', 'import sys, sysconfig; assert sys.version_info[:2] == (3,14) and sysconfig.get_platform() == "win-amd64", "64-bit Windows Python 3.14 is required on the build machine"')
    foreach ($parent in @($Generated, $Program)) {
        $item = New-Item -ItemType Directory -Path $parent -Force
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Invalid staging root $parent" }
    }
    if ($ReuseRuntime -and (-not (Test-Path -LiteralPath (Join-Path $Runtime 'python.exe')) -or
        ((Get-Item -LiteralPath $Runtime).Attributes -band [IO.FileAttributes]::ReparsePoint))) {
        throw 'Cannot reuse a missing or redirected Python runtime'
    }
    $refreshDirectories = if ($ReuseRuntime) { @($Application) } else { @($Runtime, $Application) }
    foreach ($directory in $refreshDirectories) {
        if (Test-Path -LiteralPath $directory) {
            $resolved = (Resolve-Path -LiteralPath $directory).Path
            $expected = [IO.Path]::GetFullPath($directory)
            if ($resolved -ne $expected -or ((Get-Item -LiteralPath $directory).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                throw "Unexpected staging path $resolved"
            }
            Remove-Item -LiteralPath $resolved -Recurse -Force
        }
        New-Item -ItemType Directory -Path $directory | Out-Null
    }
    if (-not $ReuseRuntime) {
        $RuntimeArchive = Join-Path $Generated "python-$PythonVersion-embed-amd64.zip"
        Get-BuildFile "https://www.python.org/ftp/python/$PythonVersion/python-$PythonVersion-embed-amd64.zip" $RuntimeArchive
        Expand-Archive -LiteralPath $RuntimeArchive -DestinationPath $Runtime
        @('python314.zip', '.', 'Lib\site-packages', '..\app', 'import site') |
            Set-Content -LiteralPath (Join-Path $Runtime 'python314._pth') -Encoding ASCII

        $pipArgs = @('-m', 'pip', 'install', '--disable-pip-version-check', '--no-compile', '--target',
            (Join-Path $Runtime 'Lib\site-packages'), '-r', (Join-Path $Root 'requirements.txt'))
        if ($Wheelhouse) {
            $pipArgs += @('--no-index', '--find-links', (Resolve-Path -LiteralPath $Wheelhouse).Path)
        }
        Invoke-Checked $Python ($pipArgs + '--ignore-installed')
    }

    if (-not $SkipNpmInstall) {
        Invoke-Checked 'npm.cmd' @('--prefix', (Join-Path $Root 'frontend'), 'ci', '--no-audit', '--no-fund')
    }
    $dist = Join-Path $Application 'frontend\dist'
    Invoke-Checked 'npm.cmd' @('--prefix', (Join-Path $Root 'frontend'), 'run', 'build', '--', '--outDir', $dist, '--emptyOutDir')
    $files = & git -C $Root -c core.quotepath=false ls-files --cached --others --exclude-standard -- backend/__init__.py backend/app
    if ($LASTEXITCODE -ne 0 -or -not $files) { throw 'Unable to enumerate backend application files' }
    $files += @('LICENSE', 'THIRD_PARTY_NOTICES.md', 'scripts/render_office_pdf.ps1', 'scripts/render_powerpoint.ps1', 'scripts/maintenance/backup.py')
    foreach ($file in $files) {
        $destination = Join-Path $Application $file
        New-Item -ItemType Directory -Path (Split-Path -Parent $destination) -Force | Out-Null
        Copy-Item -LiteralPath (Join-Path $Root $file) -Destination $destination
    }
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'runner.py') -Destination (Join-Path $Application 'desktop_runner.py')
    Invoke-Checked (Join-Path $Runtime 'python.exe') @('-B', '-c', 'import sqlite3, cv2, pymupdf, onnxruntime; from rapidocr import RapidOCR; sqlite3.connect(":memory:").execute("CREATE VIRTUAL TABLE test USING fts5(body)"); RapidOCR()')
}

if (-not $StageOnly) {
    if (-not (Test-Path -LiteralPath (Join-Path $Application 'desktop_runner.py')) -or
        -not (Test-Path -LiteralPath (Join-Path $Runtime 'python.exe'))) {
        throw 'Build the application and Python runtime before packaging'
    }
    $SdkArchive = Join-Path $Generated 'webview2-sdk.zip'
    $Sdk = Join-Path $Generated 'webview2-sdk'
    Get-BuildFile "https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/$WebViewVersion/microsoft.web.webview2.$WebViewVersion.nupkg" $SdkArchive
    if (-not (Test-Path -LiteralPath (Join-Path $Sdk 'lib\net462\Microsoft.Web.WebView2.WinForms.dll'))) {
        Expand-Archive -LiteralPath $SdkArchive -DestinationPath $Sdk -Force
    }
    $Core = Join-Path $Sdk 'lib\net462\Microsoft.Web.WebView2.Core.dll'
    $WinForms = Join-Path $Sdk 'lib\net462\Microsoft.Web.WebView2.WinForms.dll'
    $Loader = Join-Path $Sdk 'runtimes\win-x64\native\WebView2Loader.dll'
    Copy-Item -LiteralPath $Core,$WinForms,$Loader -Destination $Program -Force
    Copy-Item -LiteralPath (Join-Path $Sdk 'LICENSE.txt') -Destination (Join-Path $Program 'WebView2-SDK-LICENSE.txt') -Force
    $Ui = Join-Path $Program 'ui'
    New-Item -ItemType Directory -Path $Ui -Force | Out-Null
    Get-ChildItem -LiteralPath (Join-Path $PSScriptRoot 'ui') -File | Copy-Item -Destination $Ui -Force
    Set-Content -LiteralPath (Join-Path $Program '.study-assistant-program') -Value 'Study Assistant Windows Desktop' -Encoding ascii
    $Icon = Join-Path $PSScriptRoot 'icons\study-assistant.ico'
    $Compiler = Join-Path $env:windir 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
    $Executable = Join-Path $Program 'StudyAssistant.exe'
    Invoke-Checked $Compiler @('/nologo', '/target:winexe', '/platform:x64', '/optimize+', '/codepage:65001', '/utf8output',
        "/out:$Executable", "/win32icon:$Icon", "/win32manifest:$(Join-Path $PSScriptRoot 'desktop.manifest')",
        '/r:System.Windows.Forms.dll', '/r:System.Drawing.dll', '/r:System.Web.Extensions.dll', '/r:System.Net.Http.dll', '/r:System.IO.Compression.dll', '/r:System.IO.Compression.FileSystem.dll', "/r:$Core", "/r:$WinForms",
        (Join-Path $PSScriptRoot 'StudyAssistant.cs'), (Join-Path $PSScriptRoot 'DesktopProfile.cs'),
        (Join-Path $PSScriptRoot 'DesktopLink.cs'))

    $Redistributable = Join-Path $Generated 'vc_redist.x64.exe'
    Get-BuildFile 'https://aka.ms/vs/17/release/vc_redist.x64.exe' $Redistributable
    if ($OfflineSetup) {
        $WebViewRuntime = Join-Path $Generated 'MicrosoftEdgeWebView2RuntimeInstallerX64.exe'
        Get-BuildFile 'https://go.microsoft.com/fwlink/?linkid=2124701' $WebViewRuntime
    } else {
        $WebViewRuntime = Join-Path $Generated 'MicrosoftEdgeWebView2Setup.exe'
        Get-BuildFile 'https://go.microsoft.com/fwlink/p/?LinkId=2124703' $WebViewRuntime
    }
    Test-MicrosoftSignature $Redistributable
    Test-MicrosoftSignature $WebViewRuntime

    if (-not $MakeNsis) {
        $command = Get-Command makensis.exe -ErrorAction SilentlyContinue
        $MakeNsis = if ($command) { $command.Source } else { Join-Path ${env:ProgramFiles(x86)} 'NSIS\makensis.exe' }
    }
    if (-not (Test-Path -LiteralPath $MakeNsis)) {
        throw 'Install NSIS 3.11 or specify the path to makensis.exe with -MakeNsis'
    }
    $Version = (Get-Content -Raw -LiteralPath (Join-Path $Root 'frontend\package.json') | ConvertFrom-Json).version
    $ReleaseDir = Join-Path $Root 'release-builds'
    New-Item -ItemType Directory -Path $ReleaseDir -Force | Out-Null
    $BaseName = "study-assistant-v$Version-windows-x64"
    if ($BuildRevision -gt 0) { $BaseName += "-r$BuildRevision" }
    $SetupName = if ($OfflineSetup) { "$BaseName-offline-setup.exe" } else { "$BaseName-setup.exe" }
    $StagedSetup = Join-Path $Generated $SetupName
    Invoke-Checked $MakeNsis @('/INPUTCHARSET', 'UTF8', '/V2', "/DVERSION=$Version", "/DBUILD_REVISION=$BuildRevision", "/DSETUP=$StagedSetup",
        "/DPAYLOAD=$Program", "/DAPP_ICON=$Icon", "/DVC_REDIST=$Redistributable", "/DWEBVIEW_REDIST=$WebViewRuntime",
        (Join-Path $PSScriptRoot 'setup.nsi'))
    Publish-DesktopArtifact $StagedSetup (Join-Path $ReleaseDir $SetupName)
    if ($SetupOnly) { return }

    $PortableScript = @'
from pathlib import Path
import sys
from zipfile import ZIP_DEFLATED, ZipFile

program, output = map(Path, sys.argv[1:])
with ZipFile(output, "w", compression=ZIP_DEFLATED, compresslevel=5) as archive:
    archive.writestr("StudyAssistant/StudyAssistant.portable", "Study Assistant portable distribution\n")
    for entry in sorted(program.rglob("*")):
        if entry.is_file():
            archive.write(entry, "StudyAssistant/" + entry.relative_to(program).as_posix())
'@
    $ZipName = "$BaseName-portable.zip"
    $StagedZip = Join-Path $Generated $ZipName
    Invoke-Checked (Join-Path $Runtime 'python.exe') @('-B', '-c', $PortableScript, $Program, $StagedZip)
    Publish-DesktopArtifact $StagedZip (Join-Path $ReleaseDir $ZipName)
}
