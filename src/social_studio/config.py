"""Centralized configuration loaded from .env with platform-safe defaults."""

import os
from pathlib import Path

from dotenv import load_dotenv
from platformdirs import user_data_dir

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(
    os.getenv("SOCIAL_STUDIO_DATA_DIR") or user_data_dir("SocialStudio", "SocialStudio")
)

COMFYUI_HOST = os.getenv("COMFYUI_HOST", "127.0.0.1")
COMFYUI_PORT = int(os.getenv("COMFYUI_PORT", "8188"))
COMFYUI_URL = os.getenv("COMFYUI_URL", f"http://{COMFYUI_HOST}:{COMFYUI_PORT}")

OUTPUTS_DIR = Path(os.getenv("OUTPUTS_DIR", str(PROJECT_ROOT / "outputs")))
DB_PATH = Path(os.getenv("SOCIAL_STUDIO_DB_PATH", str(PROJECT_ROOT / "social_studio.db")))
BRAND_LOGO_PATH = Path(os.getenv("BRAND_LOGO_PATH", str(PROJECT_ROOT / "brand_logo.png")))
LOGOS_DIR = Path(os.getenv("LOGOS_DIR", str(PROJECT_ROOT / "assets" / "logos")))

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5-coder:7b")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-3-5-haiku-latest")
SOCIAL_STUDIO_API_KEY = os.getenv("SOCIAL_STUDIO_API_KEY", "")

TEMPLATES_DIR = PROJECT_ROOT / "templates"
STATIC_DIR = PROJECT_ROOT / "static"
