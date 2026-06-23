@echo off
REM Build HSB Remote-Access Monitor → onedir bundle.
REM Run từ repo root (D:\Dev\HSB_network) hoặc từ scripts\ — script tự tìm đường.
REM
REM Yêu cầu: pyinstaller (`pip install pyinstaller`).
REM Output: dist\HSB-RemoteAccess-Monitor\ (folder ~40MB; exe 3.6MB + _internal\).
REM Lý do dùng --onedir thay vì --onefile: Defender ML hay false-positive
REM "Trojan:Win32/Bearfoos.A!ml" với bootloader onefile (tự giải nén ra TEMP).
REM Onedir không cần unpack → tỉ lệ flag thấp hơn nhiều.
REM
REM .netdevices.env KHÔNG bundle. Đặt cạnh exe sau khi build hoặc set HSB_NETDEVICES.

setlocal
pushd "%~dp0\.."

where pyinstaller >nul 2>&1
if errorlevel 1 (
    echo [ERROR] pyinstaller chưa cài. Chạy: pip install pyinstaller
    popd & exit /b 1
)

echo === Building HSB-RemoteAccess-Monitor (onedir) ===
pyinstaller ^
    --noconfirm ^
    --onedir ^
    --windowed ^
    --name HSB-RemoteAccess-Monitor ^
    --hidden-import paramiko ^
    --hidden-import cryptography ^
    --hidden-import requests ^
    --hidden-import urllib3 ^
    --hidden-import charset_normalizer ^
    --hidden-import idna ^
    --collect-submodules paramiko ^
    --collect-submodules cryptography ^
    --collect-submodules requests ^
    --add-data "scripts\find_seb_users.ps1;." ^
    scripts\gui_remote_access.py

if errorlevel 1 (
    echo [ERROR] PyInstaller fail.
    popd & exit /b 1
)

echo.
echo === Done ===
echo Output folder: %CD%\dist\HSB-RemoteAccess-Monitor\
echo Run:           %CD%\dist\HSB-RemoteAccess-Monitor\HSB-RemoteAccess-Monitor.exe
echo.
echo Trước khi chạy exe:
echo   - Copy NGUYEN FOLDER HSB-RemoteAccess-Monitor\ (gồm exe + _internal\) lên máy đích.
echo   - Đặt file .netdevices.env vào CÙNG folder với exe.
echo   - Hoặc set env var HSB_NETDEVICES=path\to\.netdevices.env
echo.
echo Nếu Defender vẫn flag → Submit hash lên https://www.microsoft.com/wdsi/filesubmission
echo (FP), hoặc add Defender exclusion cho folder.
popd
endlocal
