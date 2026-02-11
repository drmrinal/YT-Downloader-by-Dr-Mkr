@echo off
setlocal enabledelayedexpansion
title YT Downloader Setup - Dr. Mkr

echo =========================================
echo   YT Downloader by Dr. Mkr - Setup
echo =========================================
echo.

:: ---- Check Python ----
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Python not found.
    echo Please install Python 3.9+ and CHECK "Add Python to PATH".
    echo https://www.python.org/downloads/windows/
    pause
    exit /b
)

echo ✅ Python detected
echo.

:: ---- Create Virtual Environment ----
if not exist venv (
    echo 🔧 Creating virtual environment...
    python -m venv venv
)

:: ---- Activate VENV ----
call venv\Scripts\activate

:: ---- Upgrade pip ----
echo 🔄 Updating pip...
python -m pip install --upgrade pip >nul

:: ---- Install dependencies ----
echo 📦 Installing yt-dlp...
pip install -r requirements.txt

:: ---- FFmpeg Setup ----
if not exist tools\ffmpeg\ffmpeg.exe (
    echo 🎥 FFmpeg not found. Downloading...
    mkdir tools\ffmpeg

    powershell -Command ^
      "Invoke-WebRequest https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip -OutFile ffmpeg.zip"

    powershell -Command ^
      "Expand-Archive ffmpeg.zip -DestinationPath tools\ffmpeg -Force"

    del ffmpeg.zip

    for /d %%D in (tools\ffmpeg\ffmpeg-*) do (
        move %%D\bin\ffmpeg.exe tools\ffmpeg\
        move %%D\bin\ffprobe.exe tools\ffmpeg\
        rmdir /s /q %%D
    )
)

echo ✅ FFmpeg ready
echo.

echo 🚀 Setup complete!
echo Launching YT Downloader...
echo.

start "" venv\Scripts\pythonw.exe yt-downloader.py
exit
