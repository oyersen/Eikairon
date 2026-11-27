"""Default ComfyUI API workflow builders with typed node IDs."""

import random
from typing import Any, TypedDict


class WorkflowNode(TypedDict):
    class_type: str
    inputs: dict[str, Any]


NODE_KSAMPLER = "ksampler"
NODE_CHECKPOINT = "checkpoint_loader"
NODE_EMPTY_LATENT = "empty_latent"
NODE_CLIP_POSITIVE = "clip_positive"
NODE_CLIP_NEGATIVE = "clip_negative"
NODE_VAE_DECODE = "vae_decode"
NODE_SAVE_IMAGE = "save_image"
NODE_UPSCALE_LOADER = "upscale_loader"
NODE_IMAGE_UPSCALE = "image_upscale"
NODE_IMAGE_SCALE_BY = "image_scale_by"
NODE_LOAD_IMAGE = "load_image"
NODE_CANNY = "canny_preprocessor"
NODE_CONTROLNET_LOADER = "controlnet_loader"
NODE_CONTROLNET_APPLY = "controlnet_apply"
NODE_VAE_ENCODE = "vae_encode"

CONTROLNET_MODELS = {
    "canny": "controlnet-canny-sdxl-1.0-fp16.safetensors",
}


def build_txt2img_workflow(
    prompt: str,
    negative_prompt: str = "",
    checkpoint: str = "sd_xl_turbo_1.0_fp16.safetensors",
    width: int = 512,
    height: int = 512,
    steps: int = 4,
    cfg: float = 1.5,
    sampler_name: str = "euler_ancestral",
    scheduler: str = "normal",
    seed: int | None = None,
    filename_prefix: str = "comfyui_mcp",
    upscale: bool = False,
    upscale_model: str = "4x-UltraSharp.pth",
) -> dict[str, WorkflowNode]:
    """Build a standard ComfyUI API-format txt2img workflow graph."""
    actual_seed = seed if seed is not None else random.randint(0, 2**32 - 1)

    workflow: dict[str, WorkflowNode] = {
        NODE_KSAMPLER: {
            "class_type": "KSampler",
            "inputs": {
                "seed": actual_seed,
                "steps": steps,
                "cfg": cfg,
                "sampler_name": sampler_name,
                "scheduler": scheduler,
                "denoise": 1.0,
                "model": [NODE_CHECKPOINT, 0],
                "positive": [NODE_CLIP_POSITIVE, 0],
                "negative": [NODE_CLIP_NEGATIVE, 0],
                "latent_image": [NODE_EMPTY_LATENT, 0],
            },
        },
        NODE_CHECKPOINT: {
            "class_type": "CheckpointLoaderSimple",
            "inputs": {"ckpt_name": checkpoint},
        },
        NODE_EMPTY_LATENT: {
            "class_type": "EmptyLatentImage",
            "inputs": {"width": width, "height": height, "batch_size": 1},
        },
        NODE_CLIP_POSITIVE: {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": prompt, "clip": [NODE_CHECKPOINT, 1]},
        },
        NODE_CLIP_NEGATIVE: {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": negative_prompt, "clip": [NODE_CHECKPOINT, 1]},
        },
        NODE_VAE_DECODE: {
            "class_type": "VAEDecode",
            "inputs": {"samples": [NODE_KSAMPLER, 0], "vae": [NODE_CHECKPOINT, 2]},
        },
        NODE_SAVE_IMAGE: {
            "class_type": "SaveImage",
            "inputs": {"filename_prefix": filename_prefix, "images": [NODE_VAE_DECODE, 0]},
        },
    }

    if upscale:
        workflow[NODE_UPSCALE_LOADER] = {
            "class_type": "UpscaleModelLoader",
            "inputs": {"model_name": upscale_model},
        }
        workflow[NODE_IMAGE_UPSCALE] = {
            "class_type": "ImageUpscaleWithModel",
            "inputs": {"upscale_model": [NODE_UPSCALE_LOADER, 0], "image": [NODE_VAE_DECODE, 0]},
        }
        workflow[NODE_IMAGE_SCALE_BY] = {
            "class_type": "ImageScaleBy",
            "inputs": {
                "upscale_method": "lanczos",
                "scale_by": 0.5,
                "image": [NODE_IMAGE_UPSCALE, 0],
            },
        }
        workflow[NODE_SAVE_IMAGE]["inputs"]["images"] = [NODE_IMAGE_SCALE_BY, 0]

    return workflow


def build_controlnet_workflow(
    reference_image_name: str,
    prompt: str,
    control_type: str = "canny",
    control_strength: float = 0.75,
    negative_prompt: str = "",
    checkpoint: str = "RealVisXL_V5.0_fp16.safetensors",
    width: int = 1024,
    height: int = 1024,
    steps: int = 30,
    cfg: float = 6.0,
    sampler_name: str = "dpmpp_2m",
    scheduler: str = "karras",
    seed: int | None = None,
    filename_prefix: str = "comfyui_mcp",
    upscale: bool = False,
    upscale_model: str = "4x-UltraSharp.pth",
) -> dict[str, WorkflowNode]:
    """Build a ComfyUI txt2img workflow conditioned by a ControlNet reference image."""
    workflow = build_txt2img_workflow(
        prompt=prompt,
        negative_prompt=negative_prompt,
        checkpoint=checkpoint,
        width=width,
        height=height,
        steps=steps,
        cfg=cfg,
        sampler_name=sampler_name,
        scheduler=scheduler,
        seed=seed,
        filename_prefix=filename_prefix,
        upscale=upscale,
        upscale_model=upscale_model,
    )

    cn_model = CONTROLNET_MODELS.get(control_type, CONTROLNET_MODELS["canny"])
    workflow[NODE_LOAD_IMAGE] = {
        "class_type": "LoadImage",
        "inputs": {"image": reference_image_name},
    }
    workflow[NODE_CANNY] = {
        "class_type": "Canny",
        "inputs": {"image": [NODE_LOAD_IMAGE, 0], "low_threshold": 0.4, "high_threshold": 0.8},
    }
    workflow[NODE_CONTROLNET_LOADER] = {
        "class_type": "ControlNetLoader",
        "inputs": {"control_net_name": cn_model},
    }
    workflow[NODE_CONTROLNET_APPLY] = {
        "class_type": "ControlNetApplyAdvanced",
        "inputs": {
            "positive": [NODE_CLIP_POSITIVE, 0],
            "negative": [NODE_CLIP_NEGATIVE, 0],
            "control_net": [NODE_CONTROLNET_LOADER, 0],
            "image": [NODE_CANNY, 0],
            "strength": max(0.0, min(2.0, float(control_strength))),
            "start_percent": 0.0,
            "end_percent": 1.0,
        },
    }
    workflow[NODE_KSAMPLER]["inputs"]["positive"] = [NODE_CONTROLNET_APPLY, 0]
    workflow[NODE_KSAMPLER]["inputs"]["negative"] = [NODE_CONTROLNET_APPLY, 1]
    return workflow


def build_img2img_workflow(
    reference_image_name: str,
    prompt: str,
    denoise: float = 0.55,
    negative_prompt: str = "",
    checkpoint: str = "RealVisXL_V5.0_fp16.safetensors",
    width: int = 1024,
    height: int = 1024,
    steps: int = 30,
    cfg: float = 6.0,
    sampler_name: str = "dpmpp_2m",
    scheduler: str = "karras",
    seed: int | None = None,
    filename_prefix: str = "comfyui_mcp",
    upscale: bool = False,
    upscale_model: str = "4x-UltraSharp.pth",
) -> dict[str, WorkflowNode]:
    """Build a ComfyUI img2img workflow to preserve character/style consistency."""
    workflow = build_txt2img_workflow(
        prompt=prompt,
        negative_prompt=negative_prompt,
        checkpoint=checkpoint,
        width=width,
        height=height,
        steps=steps,
        cfg=cfg,
        sampler_name=sampler_name,
        scheduler=scheduler,
        seed=seed,
        filename_prefix=filename_prefix,
        upscale=upscale,
        upscale_model=upscale_model,
    )
    workflow[NODE_LOAD_IMAGE] = {
        "class_type": "LoadImage",
        "inputs": {"image": reference_image_name},
    }
    workflow[NODE_VAE_ENCODE] = {
        "class_type": "VAEEncode",
        "inputs": {"pixels": [NODE_LOAD_IMAGE, 0], "vae": [NODE_CHECKPOINT, 2]},
    }
    workflow[NODE_KSAMPLER]["inputs"]["latent_image"] = [NODE_VAE_ENCODE, 0]
    workflow[NODE_KSAMPLER]["inputs"]["denoise"] = max(0.15, min(0.95, float(denoise)))
    return workflow
