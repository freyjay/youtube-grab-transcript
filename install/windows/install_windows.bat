@echo off
setlocal EnableDelayedExpansion
echo Setting up YouTube Transcript ...

set "SCRIPT_DIR=%~dp0"
pushd "%SCRIPT_DIR%..\.."
set "REPO=%CD%"
popd
set "SRC=%REPO%\src"

if not exist "%SRC%\get_transcript.py" (
  echo X  src\ not found. Run this from inside the cloned repo.
  pause & exit /b 1
)

where python >nul 2>&1
if errorlevel 1 (
  echo X  Python not found on PATH. Install from python.org and tick "Add Python to PATH", then re-run.
  pause & exit /b 1
)

python -c "import tkinter" 2>nul
if errorlevel 1 (
  echo X  This Python has no Tkinter. Reinstall Python from python.org with the Tcl/Tk option.
  pause & exit /b 1
)

python -c "import youtube_transcript_api" 2>nul
if errorlevel 1 (
  echo Installing youtube-transcript-api and yt-dlp ...
  python -m pip install youtube-transcript-api yt-dlp
)

set "APPDIR=%LOCALAPPDATA%\YouTubeTranscript"
if not exist "%APPDIR%" mkdir "%APPDIR%"
copy /Y "%SRC%\get_transcript.py" "%APPDIR%\" >nul
copy /Y "%SRC%\transcript_app.py" "%APPDIR%\" >nul

set "PYW="
for /f "delims=" %%P in ('where pythonw 2^>nul') do if not defined PYW set "PYW=%%P"
if not defined PYW set "PYW=pythonw.exe"

set "SHORTCUT=%USERPROFILE%\Desktop\YouTube Transcript.lnk"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut('%SHORTCUT%'); $s.TargetPath='%PYW%'; $s.Arguments='\"%APPDIR%\transcript_app.py\"'; $s.WorkingDirectory='%APPDIR%'; $s.IconLocation='%PYW%,0'; $s.Save()"

echo.
echo DONE. Created a "YouTube Transcript" shortcut on your Desktop.
echo Double-click it to open the dashboard.
pause
