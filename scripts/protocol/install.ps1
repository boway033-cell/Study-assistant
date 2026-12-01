param(
    [switch]$NoPrompt,
    [switch]$NoShortcut
)

$scheme = "study-assistant"
$rootKey = "HKCU:\Software\Classes\$scheme"
$commandKey = Join-Path $rootKey "shell\open\command"
$handler = Join-Path $PSScriptRoot "handler.ps1"

if (-not (Test-Path -LiteralPath $handler)) {
    throw "找不到协议处理器：$handler"
}

if (-not (Test-Path -LiteralPath $commandKey)) {
    New-Item -Path $commandKey -Force | Out-Null
}
Set-Item -Path $rootKey -Value "URL:Study Assistant Protocol"
New-ItemProperty -Path $rootKey -Name "URL Protocol" -Value "" -PropertyType String -Force | Out-Null
$command = '"powershell.exe" -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "' + $handler + '" "%1"'
$activeCommand = (Get-Item -LiteralPath $commandKey).GetValue("")
$desktopCommand = (Get-Item -LiteralPath $rootKey).GetValue("DesktopCommand")
if ($desktopCommand -and $activeCommand -eq $desktopCommand) {
    New-ItemProperty -Path $rootKey -Name "PreviousCommand" -Value $command -PropertyType String -Force | Out-Null
    Write-Host "桌面版继续处理学习助手链接。"
} else {
    Set-Item -Path $commandKey -Value $command
    Write-Host "处理器：$handler"
}

Write-Host "已注册：study-assistant://open"
if (-not $NoShortcut) {
    $desktop = [Environment]::GetFolderPath("DesktopDirectory")
    if ($desktop) {
        $shortcut = Join-Path $desktop "打开学习助手.url"
        $shortcutText = "[InternetShortcut]`r`nURL=study-assistant://open`r`n"
        [IO.File]::WriteAllText($shortcut, $shortcutText, (New-Object Text.UTF8Encoding($false)))
        Write-Host "桌面入口：$shortcut"
    }
}
if (-not $NoPrompt) { Read-Host "按 Enter 关闭" | Out-Null }
