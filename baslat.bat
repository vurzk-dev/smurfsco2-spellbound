@echo off
cd /d "%~dp0"
start "" http://localhost:8123/
python server\server.py 8123
pause
