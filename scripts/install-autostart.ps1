<#
.SYNOPSIS
  Starts the My New Tab server automatically, hidden, every time you log in to Windows.

.DESCRIPTION
  Registers a Task Scheduler task for the current user only (no admin rights needed).
  The task runs .venv\Scripts\pythonw.exe -m server from the project folder, restarts the
  server if it crashes, and starts it immediately after installing.

  Also registers a small helper with Firefox (native messaging), so the new tab's "Start server"
  button can start the task when the server is off. Only the My New Tab extension may use it.

.EXAMPLE
  .\scripts\install-autostart.ps1              # install and start now
  .\scripts\install-autostart.ps1 -Uninstall   # stop and remove
#>
param([switch]$Uninstall)

$ErrorActionPreference = 'Stop'
$TaskName = 'MyNewTab Server'
$Root = Split-Path -Parent $PSScriptRoot
$Pythonw = Join-Path $Root '.venv\Scripts\pythonw.exe'
$HostName = 'my_new_tab'
$HostManifest = Join-Path $Root 'data\native-host.json'
$HostKey = "HKCU:\Software\Mozilla\NativeMessagingHosts\$HostName"

if ($Uninstall) {
    if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
        Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        Write-Host "Removed '$TaskName'."
    } else {
        Write-Host "'$TaskName' is not installed."
    }
    if (Test-Path $HostKey) { Remove-Item $HostKey -Force }
    if (Test-Path $HostManifest) { Remove-Item $HostManifest -Force }
    Write-Host 'Removed the Start server helper.'
    return
}

if (-not (Test-Path $Pythonw)) {
    throw "Python environment not found at $Pythonw. Create it first (see README.md, 'Setup')."
}

$action   = New-ScheduledTaskAction -Execute $Pythonw -Argument '-m server' -WorkingDirectory $Root
$trigger  = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -RestartCount 5 -RestartInterval (New-TimeSpan -Minutes 1) `
    -MultipleInstances IgnoreNew
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Limited

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger `
    -Settings $settings -Principal $principal -Force | Out-Null
Start-ScheduledTask -TaskName $TaskName

# The "Start server" button's helper: a manifest Firefox finds through the registry.
New-Item -ItemType Directory -Force (Split-Path $HostManifest) | Out-Null
$hostInfo = [ordered]@{
    name               = $HostName
    description        = 'Starts the My New Tab server'
    path               = (Join-Path $Root 'scripts\native_host.bat')
    type               = 'stdio'
    allowed_extensions = @('my-new-tab@local')
}
[IO.File]::WriteAllText($HostManifest, ($hostInfo | ConvertTo-Json))  # UTF-8 without BOM
New-Item -Path $HostKey -Force | Out-Null
Set-Item -Path $HostKey -Value $HostManifest

Write-Host "Installed '$TaskName'. The server now starts at every login and is running now at http://127.0.0.1:7777"
Write-Host 'Registered the Start server helper for Firefox.'
