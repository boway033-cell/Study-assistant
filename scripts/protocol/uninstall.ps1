$rootKey = "HKCU:\Software\Classes\study-assistant"
if (Test-Path -LiteralPath $rootKey) {
    $desktopCommand = (Get-Item -LiteralPath $rootKey).GetValue("DesktopCommand")
    $commandKey = Join-Path $rootKey "shell\open\command"
    if ($desktopCommand -and (Test-Path -LiteralPath $commandKey) -and
        (Get-Item -LiteralPath $commandKey).GetValue("") -eq $desktopCommand) {
        Remove-ItemProperty -LiteralPath $rootKey -Name "PreviousCommand" -ErrorAction SilentlyContinue
        Write-Host "已移除网页版协议处理器。桌面版继续处理学习助手链接。"
        return
    }
    Remove-Item -LiteralPath $rootKey -Recurse -Force
    Write-Host "已移除 study-assistant:// 协议注册"
} else {
    Write-Host "协议尚未注册"
}
# This script only changes the current user's URL protocol registration.
