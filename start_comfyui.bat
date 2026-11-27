@echo off
cd /d "%~dp0"
echo Starting local ComfyUI server on http://127.0.0.1:8188 ...
".\ComfyUI_engine\.venv\Scripts\python.exe" -u "ComfyUI_engine\main.py" --listen 127.0.0.1 --port 8188
pause
