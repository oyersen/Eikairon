"""FastAPI web application for Local Social Media Content Studio."""

import asyncio
import base64
import hmac
import random
from contextlib import asynccontextmanager
from typing import Any

import httpx
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request, Security
from fastapi.responses import HTMLResponse
from fastapi.security.api_key import APIKeyHeader
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from comfyui_mcp.client import ComfyUIClient, ComfyUIError
from comfyui_mcp.workflows import build_controlnet_workflow, build_txt2img_workflow
from social_studio import config, db
from social_studio.comfy_launcher import ensure_comfyui_running, is_comfyui_running
from social_studio.config import (
    BRAND_LOGO_PATH,
    COMFYUI_URL,
    LLM_PROVIDER,
    OLLAMA_URL,
    OUTPUTS_DIR,
    STATIC_DIR,
    TEMPLATES_DIR,
)
from social_studio.image_ops import apply_brand_overlay
from social_studio.instagram import delete_ig_token, has_ig_token, set_ig_token
from social_studio.llm_providers import enhance_prompt_with_llm
from social_studio.profiles import get_profile
from social_studio.prompt_gen import build_prompt_and_caption
from social_studio.scheduler import configure_scheduler
from social_studio.secrets_store import delete_secret, has_secret, set_secret

OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
STATIC_DIR.mkdir(parents=True, exist_ok=True)
TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)

_scheduler = AsyncIOScheduler()
_comfy = ComfyUIClient(base_url=COMFYUI_URL, output_dir=OUTPUTS_DIR)
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

ASPECT_RATIOS = {
    "1:1": (1024, 1024),
    "4:5": (896, 1152),
    "9:16": (768, 1344),
    "16:9": (1344, 768),
    "fast_512": (512, 512),
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    settings = db.get_settings()
    configure_scheduler(
        _scheduler,
        settings.get("schedule_times", "09:00,13:00,18:00,21:00"),
        timezone=settings.get("timezone", "Europe/Istanbul"),
    )
    _scheduler.start()
    try:
        yield
    finally:
        _scheduler.shutdown(wait=False)


app = FastAPI(title="Eikairon — Doğru anda görünen kare.", lifespan=lifespan)
app.mount("/outputs", StaticFiles(directory=str(OUTPUTS_DIR)), name="outputs")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def verify_api_key(api_key: str | None = Security(_api_key_header)) -> None:
    expected = config.SOCIAL_STUDIO_API_KEY.strip()
    if expected and (not api_key or not hmac.compare_digest(api_key, expected)):
        raise HTTPException(status_code=401, detail="Geçersiz veya eksik API anahtarı.")


api_router = APIRouter(prefix="/api", dependencies=[Depends(verify_api_key)])


class GenerateRequest(BaseModel):
    topic: str = ""
    subject: str = ""
    setting: str = ""
    details: str = ""
    profile_id: str = "studio_sdxl"
    aspect_ratio: str = "1:1"
    quality: str = "balanced"
    shot_type: str = "auto"
    lens: str = "auto"
    lighting: str = "auto"
    film_style: str = "auto"
    negative_prompt: str = "blurry, watermark, text, low quality, deformed"
    overlay_title: str = ""
    apply_logo: bool = False
    upscale: bool = False
    reference_image: str | None = None
    control_type: str = "none"
    control_strength: float = 0.75
    batch_count: int = 1
    platform: str = "instagram"
    lang: str = "tr"
    llm_provider: str = LLM_PROVIDER
    seed: int | None = None


class SettingsUpdate(BaseModel):
    ig_user_id: str | None = None
    public_base_url: str | None = None
    schedule_times: str | None = None
    timezone: str | None = None
    auto_topic: str | None = None
    auto_enabled: str | None = None
    brand_font: str | None = None
    brand_title_color: str | None = None
    brand_bar_color: str | None = None
    brand_logo_position: str | None = None
    brand_logo_scale: str | None = None


class TokenUpdate(BaseModel):
    ig_user_id: str
    ig_access_token: str


class SecretsUpdate(BaseModel):
    openai_api_key: str | None = None
    anthropic_api_key: str | None = None


ALLOWED_SECRET_KEYS = {"openai_api_key", "anthropic_api_key"}


@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, "dashboard.html")


@api_router.post("/generate")
async def api_generate(req: GenerateRequest) -> dict[str, Any]:
    width, height = ASPECT_RATIOS.get(req.aspect_ratio, (1024, 1024))
    prof = get_profile(req.profile_id)
    count = max(1, min(5, req.batch_count))
    prompt, caption = build_prompt_and_caption(
        topic=req.topic,
        subject=req.subject,
        setting=req.setting,
        details=req.details,
        shot_type=req.shot_type,
        lens=req.lens,
        lighting=req.lighting,
        film_style=req.film_style,
        platform=req.platform,
        lang=req.lang,
    )
    prompt = await enhance_prompt_with_llm(prompt, provider_id=req.llm_provider)
    if not await ensure_comfyui_running():
        raise HTTPException(status_code=503, detail="ComfyUI motoru başlatılamadı.")

    ref_name: str | None = None
    if req.reference_image and req.control_type != "none":
        raw_b64 = req.reference_image.split(",", 1)[-1]
        try:
            img_bytes = base64.b64decode(raw_b64)
            ref_name = await _comfy.upload_image_bytes(img_bytes)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Referans görsel geçersiz: {exc}") from exc

    base_seed = req.seed if req.seed is not None else random.randint(0, 2**31)
    workflows = []
    for i in range(count):
        item_seed = base_seed + i
        if ref_name is not None:
            wf = build_controlnet_workflow(
                reference_image_name=ref_name,
                prompt=prompt,
                control_type=req.control_type,
                control_strength=req.control_strength,
                negative_prompt=req.negative_prompt,
                checkpoint=prof.checkpoint,
                width=width,
                height=height,
                steps=prof.steps,
                cfg=prof.cfg,
                sampler_name=prof.sampler_name,
                scheduler=prof.scheduler,
                seed=item_seed,
                upscale=req.upscale,
            )
        else:
            wf = build_txt2img_workflow(
                prompt=prompt,
                negative_prompt=req.negative_prompt,
                checkpoint=prof.checkpoint,
                width=width,
                height=height,
                steps=prof.steps,
                cfg=prof.cfg,
                sampler_name=prof.sampler_name,
                scheduler=prof.scheduler,
                seed=item_seed,
                upscale=req.upscale,
            )
        workflows.append(wf)

    try:
        results = await asyncio.gather(*[_comfy.generate_image(wf) for wf in workflows])
    except ComfyUIError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    brand_cfg = db.get_settings()
    created_items: list[dict[str, Any]] = []
    for paths in results:
        apply_brand_overlay(
            paths[0],
            title_text=req.overlay_title,
            logo_path=BRAND_LOGO_PATH if req.apply_logo else None,
            font_path=brand_cfg.get("brand_font"),
            title_color=brand_cfg.get("brand_title_color", "#f8fafc"),
            bar_color=brand_cfg.get("brand_bar_color", "#0f172a"),
            logo_position=brand_cfg.get("brand_logo_position", "top-right"),  # type: ignore[arg-type]
            logo_scale=float(brand_cfg.get("brand_logo_scale", "0.16") or 0.16),
        )
        post_id = db.create_post(
            topic=req.topic,
            prompt=prompt,
            caption=caption,
            image_path=str(paths[0]),
            status="draft",
        )
        created_items.append({"id": post_id, "image_path": str(paths[0])})

    return {
        "id": created_items[0]["id"],
        "prompt": prompt,
        "caption": caption,
        "image_path": created_items[0]["image_path"],
        "count": len(created_items),
        "items": created_items,
    }


@api_router.post("/posts/{post_id}/approve")
async def api_approve_post(post_id: int) -> dict[str, str]:
    db.update_post_status(post_id, status="queued")
    return {"status": "queued"}


@api_router.delete("/posts/{post_id}")
async def api_delete_post(post_id: int) -> dict[str, str]:
    db.delete_post(post_id)
    return {"status": "deleted"}


@api_router.get("/posts")
async def api_posts() -> list[dict[str, Any]]:
    return db.list_posts()


@api_router.get("/settings")
async def api_get_settings() -> dict[str, str]:
    cfg = db.get_settings()
    cfg["ig_token_set"] = "true" if has_ig_token(cfg.get("ig_user_id", "")) else "false"
    cfg["openai_key_set"] = (
        "true" if (has_secret("openai_api_key") or config.OPENAI_API_KEY) else "false"
    )
    cfg["anthropic_key_set"] = (
        "true" if (has_secret("anthropic_api_key") or config.ANTHROPIC_API_KEY) else "false"
    )
    return cfg


@api_router.post("/settings")
async def api_update_settings(req: SettingsUpdate) -> dict[str, str]:
    updates = {k: v for k, v in req.model_dump().items() if v is not None}
    db.update_settings(updates)
    if "schedule_times" in updates or "timezone" in updates:
        cfg = db.get_settings()
        configure_scheduler(
            _scheduler,
            cfg.get("schedule_times", "09:00,13:00,18:00,21:00"),
            timezone=cfg.get("timezone", "Europe/Istanbul"),
        )
    return await api_get_settings()


@api_router.get("/status")
async def api_status() -> dict[str, bool]:
    comfy_ok = await is_comfyui_running(COMFYUI_URL)
    ollama_ok = False
    try:
        async with httpx.AsyncClient(timeout=1.5) as client:
            resp = await client.get(f"{OLLAMA_URL.rstrip('/')}/api/tags")
            ollama_ok = resp.status_code == 200
    except httpx.HTTPError:
        ollama_ok = False
    return {"comfyui": comfy_ok, "ollama": ollama_ok}


@api_router.post("/settings/token")
async def api_update_token(req: TokenUpdate) -> dict[str, str]:
    set_ig_token(req.ig_user_id, req.ig_access_token)
    return {"status": "saved", "ig_token_set": "true"}


@api_router.delete("/settings/token")
async def api_delete_token() -> dict[str, str]:
    cfg = db.get_settings()
    delete_ig_token(cfg.get("ig_user_id", ""))
    return {"status": "deleted", "ig_token_set": "false"}


@api_router.post("/settings/secrets")
async def api_update_secrets(req: SecretsUpdate) -> dict[str, str]:
    if req.openai_api_key and req.openai_api_key.strip():
        set_secret("openai_api_key", req.openai_api_key)
    if req.anthropic_api_key and req.anthropic_api_key.strip():
        set_secret("anthropic_api_key", req.anthropic_api_key)
    return {
        "status": "saved",
        "openai_key_set": "true" if has_secret("openai_api_key") else "false",
        "anthropic_key_set": "true" if has_secret("anthropic_api_key") else "false",
    }


@api_router.delete("/settings/secrets/{secret_name}")
async def api_delete_secret(secret_name: str) -> dict[str, str]:
    if secret_name not in ALLOWED_SECRET_KEYS:
        raise HTTPException(status_code=400, detail="Geçersiz anahtar adı.")
    delete_secret(secret_name)
    return {"status": "deleted", "secret": secret_name}


app.include_router(api_router)
