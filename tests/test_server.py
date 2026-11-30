"""Unit tests for comfyui-mcp server and workflow builder."""

import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from comfyui_mcp.client import ComfyUIError
from comfyui_mcp.server import generate_image, get_system_stats, list_models
from comfyui_mcp.workflows import (
    NODE_CANNY,
    NODE_CLIP_NEGATIVE,
    NODE_CLIP_POSITIVE,
    NODE_CONTROLNET_APPLY,
    NODE_CONTROLNET_LOADER,
    NODE_EMPTY_LATENT,
    NODE_IMAGE_SCALE_BY,
    NODE_IMAGE_UPSCALE,
    NODE_KSAMPLER,
    NODE_LOAD_IMAGE,
    NODE_SAVE_IMAGE,
    NODE_UPSCALE_LOADER,
    NODE_VAE_DECODE,
    NODE_VAE_ENCODE,
    build_controlnet_workflow,
    build_img2img_workflow,
    build_ltx_video_workflow,
    build_txt2img_workflow,
)


def test_build_txt2img_workflow_sets_params():
    wf = build_txt2img_workflow(
        prompt="a cyberpunk cat",
        negative_prompt="blurry",
        width=768,
        height=512,
        steps=6,
        cfg=2.0,
        seed=42,
    )
    assert wf[NODE_KSAMPLER]["inputs"]["seed"] == 42
    assert wf[NODE_KSAMPLER]["inputs"]["steps"] == 6
    assert wf[NODE_KSAMPLER]["inputs"]["cfg"] == 2.0
    assert wf[NODE_EMPTY_LATENT]["inputs"]["width"] == 768
    assert wf[NODE_EMPTY_LATENT]["inputs"]["height"] == 512
    assert wf[NODE_CLIP_POSITIVE]["inputs"]["text"] == "a cyberpunk cat"
    assert wf[NODE_CLIP_NEGATIVE]["inputs"]["text"] == "blurry"
    assert wf[NODE_SAVE_IMAGE]["inputs"]["images"] == [NODE_VAE_DECODE, 0]


def test_build_txt2img_workflow_with_upscale():
    wf = build_txt2img_workflow(prompt="luxury watch", upscale=True)
    assert wf[NODE_UPSCALE_LOADER]["class_type"] == "UpscaleModelLoader"
    assert wf[NODE_UPSCALE_LOADER]["inputs"]["model_name"] == "4x-UltraSharp.pth"
    assert wf[NODE_IMAGE_UPSCALE]["class_type"] == "ImageUpscaleWithModel"
    assert wf[NODE_IMAGE_SCALE_BY]["class_type"] == "ImageScaleBy"
    assert wf[NODE_SAVE_IMAGE]["inputs"]["images"] == [NODE_IMAGE_SCALE_BY, 0]


def test_build_controlnet_workflow():
    wf = build_controlnet_workflow(
        reference_image_name="ref.png",
        prompt="studio product shot",
        control_type="canny",
        control_strength=0.8,
        seed=99,
    )
    assert wf[NODE_LOAD_IMAGE]["class_type"] == "LoadImage"
    assert wf[NODE_LOAD_IMAGE]["inputs"]["image"] == "ref.png"
    assert wf[NODE_CANNY]["class_type"] == "Canny"
    assert wf[NODE_CONTROLNET_LOADER]["class_type"] == "ControlNetLoader"
    assert wf[NODE_CONTROLNET_APPLY]["class_type"] == "ControlNetApplyAdvanced"
    assert wf[NODE_CONTROLNET_APPLY]["inputs"]["strength"] == 0.8
    assert wf[NODE_KSAMPLER]["inputs"]["positive"] == [NODE_CONTROLNET_APPLY, 0]
    assert wf[NODE_KSAMPLER]["inputs"]["negative"] == [NODE_CONTROLNET_APPLY, 1]


def test_build_img2img_workflow():
    wf = build_img2img_workflow(
        reference_image_name="char_ref.png",
        prompt="same character in a cafe",
        denoise=0.45,
        seed=77,
    )
    assert wf[NODE_LOAD_IMAGE]["inputs"]["image"] == "char_ref.png"
    assert wf[NODE_VAE_ENCODE]["class_type"] == "VAEEncode"
    assert wf[NODE_KSAMPLER]["inputs"]["latent_image"] == [NODE_VAE_ENCODE, 0]
    assert wf[NODE_KSAMPLER]["inputs"]["denoise"] == 0.45


def test_build_ltx_video_workflow():
    t2v = build_ltx_video_workflow(prompt="ocean waves", seed=11)
    assert t2v[NODE_EMPTY_LATENT]["class_type"] == "EmptyLTXVLatentVideo"
    assert t2v["save_video"]["class_type"] == "SaveAnimatedWEBP"

    i2v = build_ltx_video_workflow(prompt="ocean waves", reference_image_name="wave.png", seed=12)
    assert i2v["ltxv_img2vid"]["class_type"] == "LTXVImgToVideo"
    assert i2v[NODE_LOAD_IMAGE]["inputs"]["image"] == "wave.png"


@pytest.mark.asyncio
async def test_generate_image_validates_dimensions():
    result = await generate_image(prompt="test", width=513, height=512)
    assert "divisible by 8" in result


@pytest.mark.asyncio
async def test_generate_image_success(tmp_path: Path):
    fake_file = tmp_path / "out.png"
    with patch("comfyui_mcp.server._client.generate_image", new_callable=AsyncMock) as mock_gen:
        mock_gen.return_value = [fake_file]
        result = await generate_image(prompt="a red apple", seed=123)

    data = json.loads(result)
    assert data["status"] == "success"
    assert data["files"] == [str(fake_file)]


@pytest.mark.asyncio
async def test_generate_image_handles_comfyui_error():
    with patch("comfyui_mcp.server._client.generate_image", new_callable=AsyncMock) as mock_gen:
        mock_gen.side_effect = ComfyUIError("Connection refused")
        result = await generate_image(prompt="a red apple")

    assert "ComfyUI error: Connection refused" in result


@pytest.mark.asyncio
async def test_list_models_success():
    with patch("comfyui_mcp.server._client.list_checkpoints", new_callable=AsyncMock) as mock_list:
        mock_list.return_value = ["sd_xl_turbo_1.0_fp16.safetensors"]
        result = await list_models()

    data = json.loads(result)
    assert data["checkpoints"] == ["sd_xl_turbo_1.0_fp16.safetensors"]


@pytest.mark.asyncio
async def test_get_system_stats_success():
    with patch("comfyui_mcp.server._client.get_system_stats", new_callable=AsyncMock) as mock_stats:
        mock_stats.return_value = {"devices": [{"name": "RTX 5050"}]}
        result = await get_system_stats()

    data = json.loads(result)
    assert data["devices"][0]["name"] == "RTX 5050"
