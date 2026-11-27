"""Auto-launcher for local ComfyUI engine."""

import asyncio
import logging
import subprocess
from pathlib import Path

import httpx

from social_studio.config import COMFYUI_HOST, COMFYUI_PORT, COMFYUI_URL

logger = logging.getLogger(__name__)


async def is_comfyui_running(base_url: str = COMFYUI_URL) -> bool:
    """Return True if ComfyUI responds on /system_stats."""
    async with httpx.AsyncClient(timeout=2.0) as client:
        try:
            resp = await client.get(f"{base_url.rstrip('/')}/system_stats")
            return resp.status_code == 200
        except httpx.HTTPError:
            return False


async def ensure_comfyui_running(
    base_url: str = COMFYUI_URL,
    engine_dir: Path = Path("ComfyUI_engine"),
    wait_seconds: int = 45,
) -> bool:
    """Start local ComfyUI_engine in background if it is not already running."""
    if await is_comfyui_running(base_url):
        return True

    python_exe = engine_dir / ".venv" / "Scripts" / "python.exe"
    main_py = engine_dir / "main.py"
    if not python_exe.is_file() or not main_py.is_file():
        logger.warning("ComfyUI_engine not found at %s", engine_dir)
        return False

    logger.info("Starting ComfyUI_engine automatically...")
    subprocess.Popen(
        [
            str(python_exe),
            "-u",
            str(main_py),
            "--listen",
            COMFYUI_HOST,
            "--port",
            str(COMFYUI_PORT),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    for _ in range(wait_seconds):
        await asyncio.sleep(1)
        if await is_comfyui_running(base_url):
            logger.info("ComfyUI_engine is ready.")
            return True
    return False
