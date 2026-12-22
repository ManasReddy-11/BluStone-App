@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
 py -3.13 -m venv .venv || exit /b 1
 .venv\Scripts\python.exe -m pip install -r requirements.txt || exit /b 1
)
 .venv\Scripts\python.exe manage.py showmigrations --plan | findstr /L /C:"[ ]" >nul
if not errorlevel 1 .venv\Scripts\python.exe scripts\backup_local.py || exit /b 1
.venv\Scripts\python.exe manage.py migrate || exit /b 1
if not exist .private\demo.txt .venv\Scripts\python.exe manage.py demo || exit /b 1
echo Open http://127.0.0.1:8000/ - user demo - password stored in .private\demo.txt
.venv\Scripts\python.exe -m waitress --listen=127.0.0.1:8000 hire.wsgi:application