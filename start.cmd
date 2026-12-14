@echo off
cd /d "%~dp0"
set PORT=8775
echo http://127.0.0.1:8775/
start "" "http://127.0.0.1:8775/"
python server.py
