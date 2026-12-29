#!/bin/sh
set -e
cd "$(dirname "$0")"
command -v ollama >/dev/null || { echo "Install Ollama first: https://ollama.com/download"; exit 1; }
ollama show granite3.3:2b >/dev/null 2>&1 || ollama pull granite3.3:2b
ollama show nomic-embed-text >/dev/null 2>&1 || ollama pull nomic-embed-text
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt
.venv/bin/python app.py
