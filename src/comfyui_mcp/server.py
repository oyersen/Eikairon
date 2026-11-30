"""MCP server exposing local ComfyUI image generation tools."""

import json
from typing import Any

from mcp.server.mcpserver import MCPServer

from comfyui_mcp.client import ComfyUIClient, ComfyUIError
from comfyui_mcp.workflows import build_ltx_video_workflow, build_txt2img_workflow

mcp = MCPServer("comfyui-mcp")
_client = ComfyUIClient()


@mcp.tool()
async def generate_image(
    prompt: str,
    negative_prompt: str = "",
    checkpoint: str = "sd_xl_turbo_1.0_fp16.safetensors",
    width: int = 512,
    height: int = 512,
    steps: int = 4,
    cfg: float = 1.5,
    seed: int | None = None,
) -> str:
    """Generate an image locally using ComfyUI and return the saved file path(s).

    Args:
        prompt: Positive text prompt describing the image.
        negative_prompt: Things to avoid in the generated image.
        checkpoint: Checkpoint model filename installed in ComfyUI.
        width: Image width in pixels (must be divisible by 8).
        height: Image height in pixels (must be divisible by 8).
        steps: Number of sampling steps (4 is ideal for SDXL Turbo).
        cfg: Classifier-Free Guidance scale (1.0-2.0 for Turbo, 7.0 for SD1.5/SDXL).
        seed: Optional fixed seed for reproducible results.
    """
    if width % 8 != 0 or height % 8 != 0:
        return "Error: width and height must be divisible by 8."

    workflow = build_txt2img_workflow(
        prompt=prompt,
        negative_prompt=negative_prompt,
        checkpoint=checkpoint,
        width=width,
        height=height,
        steps=steps,
        cfg=cfg,
        seed=seed,
    )
    try:
        paths = await _client.generate_image(workflow)
    except ComfyUIError as exc:
        return f"ComfyUI error: {exc}"
    return json.dumps({"status": "success", "files": [str(p) for p in paths]}, indent=2)


@mcp.tool()
async def generate_video(
    prompt: str,
    negative_prompt: str = "low quality, worst quality, deformed, jittery",
    width: int = 768,
    height: int = 512,
    length: int = 49,
    fps: int = 24,
    steps: int = 25,
    seed: int | None = None,
) -> str:
    """Generate a local video clip via LTX-Video on ComfyUI."""
    if width % 32 != 0 or height % 32 != 0:
        return "Error: width and height must be divisible by 32 for LTX-Video."
    workflow = build_ltx_video_workflow(
        prompt=prompt,
        negative_prompt=negative_prompt,
        width=width,
        height=height,
        length=length,
        fps=fps,
        steps=steps,
        seed=seed,
    )
    try:
        paths = await _client.generate_image(workflow)
    except ComfyUIError as exc:
        return f"ComfyUI error: {exc}"
    return json.dumps({"status": "success", "files": [str(p) for p in paths]}, indent=2)


@mcp.tool()
async def list_models() -> str:
    """List checkpoint models currently installed in the local ComfyUI instance."""
    try:
        models = await _client.list_checkpoints()
        return json.dumps({"checkpoints": models}, indent=2)
    except ComfyUIError as exc:
        return f"ComfyUI error: {exc}"


@mcp.tool()
async def get_system_stats() -> str:
    """Get ComfyUI system, GPU, and VRAM statistics."""
    try:
        stats: dict[str, Any] = await _client.get_system_stats()
        return json.dumps(stats, indent=2)
    except ComfyUIError as exc:
        return f"ComfyUI error: {exc}"


def main() -> None:
    """Run the ComfyUI MCP server over stdio."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
