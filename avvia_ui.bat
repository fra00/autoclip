@echo off
cd /d "%~dp0"
set "PATH=C:\Program Files\Python312;C:\Program Files\Python312\Scripts;C:\ffmpeg\bin;%PATH%"

if not exist "ffmpeg\bin\ffmpeg.exe" (
    echo FFmpeg non trovato: scaricamento automatico in corso...
    powershell -NoProfile -ExecutionPolicy Bypass -Command ^
      "$ErrorActionPreference='Stop'; ^
       [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; ^
       Invoke-WebRequest -Uri 'https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip' -OutFile 'ffmpeg_tmp.zip' -UseBasicParsing; ^
       Expand-Archive -Path 'ffmpeg_tmp.zip' -DestinationPath 'ffmpeg_tmp' -Force; ^
       New-Item -ItemType Directory -Path 'ffmpeg\bin' -Force | Out-Null; ^
       Copy-Item 'ffmpeg_tmp\ffmpeg-*\bin\*' 'ffmpeg\bin\' -Recurse -Force; ^
       Copy-Item 'ffmpeg_tmp\ffmpeg-*\LICENSE' 'ffmpeg\LICENSE.txt' -Force; ^
       Remove-Item 'ffmpeg_tmp.zip' -Force; ^
       Remove-Item 'ffmpeg_tmp' -Recurse -Force"
    if not exist "ffmpeg\bin\ffmpeg.exe" (
        echo.
        echo ERRORE: impossibile scaricare FFmpeg.
        echo Scaricalo manualmente da https://www.gyan.dev/ffmpeg/builds/ e copia la cartella bin in ffmpeg\bin
        pause
        exit /b 1
    )
)

echo.
echo ============================================
echo   AutoClip - Desktop UI (PyQt6)
echo ============================================
echo.
echo   Premi Ctrl+C nella finestra per fermare
echo.
py -3.12 -m autoclip.gui
echo.
