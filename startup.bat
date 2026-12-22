@echo off
setlocal
cd /d "%~dp0"
if /i "%~1"=="remove" (
  schtasks /Delete /TN "MEUC NVR Monitor" /F
  exit /b
)
powershell.exe -NoProfile -Command "$a=New-ScheduledTaskAction -Execute (Join-Path (Get-Location) 'start.bat') -WorkingDirectory (Get-Location).Path; $u=[Security.Principal.WindowsIdentity]::GetCurrent().Name; $t=New-ScheduledTaskTrigger -AtLogOn -User $u; $s=New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew; Register-ScheduledTask -TaskName 'MEUC NVR Monitor' -Action $a -Trigger $t -Settings $s -User $u -RunLevel Limited"
