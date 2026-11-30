"""Async HTTP/WebSocket client for local ComfyUI API."""

import asyncio
import inspect
import json
import os
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import websockets

DEFAULT_COMFYUI_URL = os.environ.get("COMFYUI_URL", "http://127.0.0.1:8188")
DEFAULT_OUTPUT_DIR = os.environ.get("COMFYUI_OUTPUT_DIR", "./outputs")


class ComfyUIError(Exception):
    """Raised when ComfyUI API returns an error or is unreachable."""


class ComfyUIClient:
    """Async client for interacting with a local ComfyUI instance."""

    def __init__(
        self,
        base_url: str = DEFAULT_COMFYUI_URL,
        output_dir: str | Path = DEFAULT_OUTPUT_DIR,
        timeout: float = 300.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.ws_url = self.base_url.replace("http://", "ws://").replace("https://", "wss://")
        self.output_dir = Path(output_dir)
        self.timeout = timeout

    async def get_system_stats(self) -> dict[str, Any]:
        """Fetch system and GPU/VRAM stats from ComfyUI."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                resp = await client.get(f"{self.base_url}/system_stats")
                resp.raise_for_status()
                return dict(resp.json())
            except httpx.HTTPError as exc:
                raise ComfyUIError(f"Failed to reach ComfyUI at {self.base_url}: {exc}") from exc

    async def list_checkpoints(self) -> list[str]:
        """Return available checkpoint filenames from CheckpointLoaderSimple node info."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                resp = await client.get(f"{self.base_url}/object_info/CheckpointLoaderSimple")
                resp.raise_for_status()
                data = resp.json()
                return list(data["CheckpointLoaderSimple"]["input"]["required"]["ckpt_name"][0])
            except (httpx.HTTPError, KeyError, IndexError) as exc:
                raise ComfyUIError(f"Failed to list checkpoints: {exc}") from exc

    async def queue_prompt(self, workflow: dict[str, Any], client_id: str) -> str:
        """Submit a workflow prompt to ComfyUI and return the prompt_id."""
        payload = {"prompt": workflow, "client_id": client_id}
        async with httpx.AsyncClient(timeout=15.0) as client:
            try:
                resp = await client.post(f"{self.base_url}/prompt", json=payload)
                resp.raise_for_status()
                data = resp.json()
                if "error" in data:
                    raise ComfyUIError(f"ComfyUI rejected prompt: {data['error']}")
                return str(data["prompt_id"])
            except httpx.HTTPError as exc:
                raise ComfyUIError(f"Failed to queue prompt: {exc}") from exc

    async def wait_for_completion(
        self,
        prompt_id: str,
        client_id: str,
        on_progress: Callable[[int, int], Any] | None = None,
    ) -> None:
        """Wait via WebSocket until the given prompt_id finishes executing."""
        ws_endpoint = f"{self.ws_url}/ws?clientId={client_id}"
        try:
            async with websockets.connect(ws_endpoint, open_timeout=10) as ws:
                while True:
                    raw = await asyncio.wait_for(ws.recv(), timeout=self.timeout)
                    if isinstance(raw, bytes):
                        continue
                    msg = json.loads(raw)
                    msg_type = msg.get("type")
                    if msg_type == "progress" and on_progress is not None:
                        pdata = msg.get("data", {})
                        val = int(pdata.get("value", 0))
                        max_val = max(1, int(pdata.get("max", 1)))
                        res = on_progress(val, max_val)
                        if inspect.isawaitable(res):
                            await res
                    elif msg_type == "executing":
                        data = msg.get("data", {})
                        if data.get("node") is None and data.get("prompt_id") == prompt_id:
                            return
                    elif msg_type == "execution_error":
                        data = msg.get("data", {})
                        if data.get("prompt_id") == prompt_id:
                            raise ComfyUIError(
                                f"Execution error: {data.get('exception_message', data)}"
                            )
        except TimeoutError as exc:
            raise ComfyUIError(f"Timed out waiting for prompt {prompt_id}") from exc
        except OSError as exc:
            raise ComfyUIError(f"WebSocket connection failed: {exc}") from exc

    async def get_history(self, prompt_id: str) -> dict[str, Any]:
        """Fetch execution history for a completed prompt_id."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"{self.base_url}/history/{prompt_id}")
            resp.raise_for_status()
            return dict(resp.json().get(prompt_id, {}))

    async def download_image(
        self, filename: str, subfolder: str = "", folder_type: str = "output"
    ) -> Path:
        """Download a generated image from ComfyUI /view endpoint to local output_dir."""
        self.output_dir.mkdir(parents=True, exist_ok=True)
        params = {"filename": filename, "subfolder": subfolder, "type": folder_type}
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(f"{self.base_url}/view", params=params)
            resp.raise_for_status()
            stem = Path(filename).stem
            suffix = Path(filename).suffix or ".png"
            dest = self.output_dir / f"{stem}_{uuid.uuid4().hex[:6]}{suffix}"
            dest.write_bytes(resp.content)
            return dest.resolve()

    async def upload_image_bytes(self, image_bytes: bytes, filename: str = "reference.png") -> str:
        """Upload raw image bytes to ComfyUI /upload/image and return stored filename."""
        files = {"image": (filename, image_bytes, "image/png")}
        data = {"overwrite": "true"}
        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                resp = await client.post(f"{self.base_url}/upload/image", files=files, data=data)
                resp.raise_for_status()
                return str(resp.json()["name"])
            except (httpx.HTTPError, KeyError) as exc:
                raise ComfyUIError(f"Failed to upload reference image: {exc}") from exc

    async def generate_image(
        self,
        workflow: dict[str, Any],
        on_progress: Callable[[int, int], Any] | None = None,
    ) -> list[Path]:
        """Queue a workflow, wait for completion, and download all output images."""
        client_id = str(uuid.uuid4())
        prompt_id = await self.queue_prompt(workflow, client_id)
        await self.wait_for_completion(prompt_id, client_id, on_progress=on_progress)
        history = await self.get_history(prompt_id)

        saved_paths: list[Path] = []
        outputs = history.get("outputs", {})
        for node_output in outputs.values():
            for img in node_output.get("images", []):
                path = await self.download_image(
                    filename=img["filename"],
                    subfolder=img.get("subfolder", ""),
                    folder_type=img.get("type", "output"),
                )
                saved_paths.append(path)

        if not saved_paths:
            raise ComfyUIError(f"Prompt {prompt_id} completed but produced no images.")
        return saved_paths
