@echo off
cd /d "%~dp0"
where ollama >nul 2>nul || (echo Install Ollama first: https://ollama.com/download & pause & exit /b 1)
ollama show granite3.3:2b >nul 2>nul || ollama pull granite3.3:2b || goto fail
ollama show nomic-embed-text >nul 2>nul || ollama pull nomic-embed-text || goto fail
if not exist .venv python -m venv .venv || goto fail
.venv\Scripts\pip install -q -r requirements.txt || goto fail
.venv\Scripts\python app.py
:fail
pause
