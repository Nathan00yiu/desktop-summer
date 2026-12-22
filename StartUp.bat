@echo off
rem Make Desktop Summer start automatically when you log in to Windows.
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Startup')+'\Desktop Summer.lnk'); $s.TargetPath='%~dp0Start Summer.bat'; $s.WorkingDirectory='%~dp0'; $s.Save()"
echo Done - Summer will start automatically when you log in.
pause
