@echo off
REM ============================================================
REM  Сборка BrightEMS Monitor в один .exe (Windows)
REM ============================================================
setlocal
cd /d "%~dp0"

echo [1/4] Установка зависимостей...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto :err

echo [2/4] Генерация иконки...
python make_icon.py
if errorlevel 1 goto :err

echo [3/4] Сборка exe (PyInstaller)...
python -m PyInstaller --noconfirm --onefile --windowed ^
  --name "BrightEMS-Monitor-v2" ^
  --icon icon.ico ^
  --add-data "icon.ico;." ^
  --collect-submodules paho ^
  --collect-all bleak ^
  --collect-all winrt ^
  main.py
if errorlevel 1 goto :err

echo [4/4] Готово.
echo.
echo   Исполняемый файл:  "%~dp0dist\BrightEMS-Monitor-v2.exe"
echo.
goto :eof

:err
echo.
echo  ОШИБКА сборки. Проверьте, что установлен Python 3.10+ и есть интернет.
exit /b 1
