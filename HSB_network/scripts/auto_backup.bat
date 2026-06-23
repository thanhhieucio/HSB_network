@echo off
REM Daily auto-backup wrapper for Windows Task Scheduler.
REM Logs each run to backups\auto_backup.log (append, with timestamp).

setlocal
set REPO=D:\Dev\HSB_network
set LOG=%REPO%\backups\auto_backup.log

cd /d %REPO%
echo. >> "%LOG%"
echo ===== %DATE% %TIME% ===== >> "%LOG%"
python "%REPO%\scripts\auto_backup.py" --devices 1,2 --retention-days 30 >> "%LOG%" 2>&1
exit /b %ERRORLEVEL%
