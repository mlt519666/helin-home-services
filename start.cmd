@echo off
cd /d "%~dp0"
set PORT=8795
echo http://127.0.0.1:8795/
if not defined DEMO_DB set DEMO_DB=helin-showcase-v4.db
if "%HELIN_DEMO%"=="0" goto private
if not exist "%DEMO_DB%" python fixture.py
python -c "from pathlib import Path; import demo_access; demo_access.domain.setup(); demo_access.provision() if not Path('activate-local.html').exists() else None"
:private
start "" "http://127.0.0.1:8795/"
python server.py
