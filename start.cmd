@echo off
cd /d "%~dp0"
set PORT=8785
echo http://127.0.0.1:8785/
start "" "http://127.0.0.1:8785/"
python server.py
