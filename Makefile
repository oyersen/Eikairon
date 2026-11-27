.PHONY: setup dev test lint bump build

setup:
	python -m venv .venv
	.\.venv\Scripts\python.exe -m pip install -e ".[dev]"

dev:
	.\.venv\Scripts\uvicorn social_studio.app:app --host 127.0.0.1 --port 8000

test:
	.\.venv\Scripts\pytest -v

lint:
	.\.venv\Scripts\ruff check src tests
	.\.venv\Scripts\mypy src

bump:
	.\.venv\Scripts\cz bump --changelog

build:
	.\.venv\Scripts\pyinstaller --noconfirm eikairon.spec
