@echo off
title ytdl - EXE Builder
color 0A

echo.
echo  ========================================
echo   ytdl - EXE Builder
echo  ========================================
echo.

echo [1/3] Installiere Abhaengigkeiten...
pip install yt-dlp customtkinter Pillow requests pyinstaller --quiet
if errorlevel 1 (
    echo FEHLER beim Installieren!
    pause
    exit /b 1
)

echo [2/3] Baue EXE...
pyinstaller --noconfirm --onefile --windowed ^
  --name "ytdl" ^
  --add-data "%LOCALAPPDATA%\Programs\Python\Python312\Lib\site-packages\customtkinter;customtkinter/" ^
  ytdl_app.py

if errorlevel 1 (
    echo.
    echo Versuche alternativen Pfad fuer customtkinter...
    for /f "delims=" %%i in ('python -c "import customtkinter, os; print(os.path.dirname(customtkinter.__file__))"') do set CTK_PATH=%%i
    pyinstaller --noconfirm --onefile --windowed ^
      --name "ytdl" ^
      --add-data "%CTK_PATH%;customtkinter/" ^
      ytdl_app.py
)

echo.
echo [3/3] Fertig!
echo.
if exist "dist\ytdl.exe" (
    echo  ✓ EXE erstellt: dist\ytdl.exe
    echo.
    echo  Starte jetzt die App...
    start "" "dist\ytdl.exe"
) else (
    echo  ! EXE nicht gefunden. Starte direkt mit Python:
    python ytdl_app.py
)

echo.
pause
