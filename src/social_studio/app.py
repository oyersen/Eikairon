"""FastAPI web application for Local Social Media Content Studio."""

import asyncio
import base64
import hmac
import json
import random
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import APIRouter, Depends, FastAPI, File, HTTPException, Request, Security, UploadFile
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.security.api_key import APIKeyHeader
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from comfyui_mcp.client import ComfyUIClient, ComfyUIError
from comfyui_mcp.workflows import (
    build_controlnet_workflow,
    build_img2img_workflow,
    build_ltx_video_workflow,
    build_txt2img_workflow,
)
from social_studio import config, db
from social_studio.comfy_launcher import ensure_comfyui_running, is_comfyui_running
from social_studio.config import (
    BRAND_LOGO_PATH,
    COMFYUI_URL,
    LLM_PROVIDER,
    LOGOS_DIR,
    OLLAMA_URL,
    OUTPUTS_DIR,
    STATIC_DIR,
    TEMPLATES_DIR,
)
from social_studio.director import produce_autonomous_video
from social_studio.image_ops import apply_brand_overlay, ensure_sample_logo
from social_studio.instagram import delete_ig_token, has_ig_token, set_ig_token
from social_studio.llm_providers import enhance_prompt_with_llm
from social_studio.profiles import get_profile
from social_studio.prompt_gen import build_prompt_and_caption
from social_studio.publishers import PublishError, get_publisher
from social_studio.scheduler import configure_scheduler
from social_studio.secrets_store import delete_secret, has_secret, set_secret

OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
STATIC_DIR.mkdir(parents=True, exist_ok=True)
TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)
LOGOS_DIR.mkdir(parents=True, exist_ok=True)

_scheduler = AsyncIOScheduler()
_comfy = ComfyUIClient(base_url=COMFYUI_URL, output_dir=OUTPUTS_DIR)
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
_latest_progress: dict[str, Any] = {"value": 0, "max": 100, "percent": 0, "stage": "idle"}


def _update_progress(value: int, max_val: int) -> None:
    pct = min(100, max(0, int(value * 100 / max(1, max_val))))
    _latest_progress.update({"value": value, "max": max_val, "percent": pct, "stage": "sampling"})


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
    ensure_sample_logo(LOGOS_DIR)
    settings = db.get_settings()
    configure_scheduler(
        _scheduler,
        settings.get("schedule_times", "09:00,13:00,18:00,21:00"),
        timezone=settings.get("timezone", "Europe/Istanbul"),
        settings=settings,
    )
    _scheduler.start()
    try:
        yield
    finally:
        _scheduler.shutdown(wait=False)


app = FastAPI(title="Eikairon — Doğru anda görünen kare.", lifespan=lifespan)
app.mount("/outputs", StaticFiles(directory=str(OUTPUTS_DIR)), name="outputs")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
app.mount("/logos", StaticFiles(directory=str(LOGOS_DIR)), name="logos")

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
    reference_filename: str | None = None
    control_type: str = "none"
    control_strength: float = 0.75
    denoise: float = 0.55
    batch_count: int = 1
    platform: str = "instagram"
    lang: str = "tr"
    llm_provider: str = LLM_PROVIDER
    seed: int | None = None


class SettingsUpdate(BaseModel):
    ig_user_id: str | None = None
    fb_page_id: str | None = None
    linkedin_author_urn: str | None = None
    public_base_url: str | None = None
    schedule_times: str | None = None
    timezone: str | None = None
    auto_topic: str | None = None
    auto_enabled: str | None = None
    fb_auto_enabled: str | None = None
    fb_schedule_times: str | None = None
    fb_auto_topic: str | None = None
    linkedin_auto_enabled: str | None = None
    linkedin_schedule_times: str | None = None
    linkedin_auto_topic: str | None = None
    brand_font: str | None = None
    brand_title_color: str | None = None
    brand_bar_color: str | None = None
    brand_logo_position: str | None = None
    brand_logo_scale: str | None = None
    brand_logo_opacity: str | None = None
    brand_watermark_text: str | None = None
    active_logo: str | None = None


class TokenUpdate(BaseModel):
    ig_user_id: str
    ig_access_token: str


class SecretsUpdate(BaseModel):
    openai_api_key: str | None = None
    anthropic_api_key: str | None = None
    fb_access_token: str | None = None
    linkedin_access_token: str | None = None
    youtube_access_token: str | None = None


class PublishRequest(BaseModel):
    platform: str = "instagram"


class VideoGenerateRequest(BaseModel):
    topic: str = ""
    subject: str = ""
    setting: str = ""
    details: str = ""
    reference_filename: str | None = None
    width: int = 768
    height: int = 512
    length: int = 49
    fps: int = 24
    steps: int = 25
    llm_provider: str = LLM_PROVIDER
    platform: str = "instagram"
    lang: str = "tr"
    seed: int | None = None


class DirectorRequest(BaseModel):
    topic: str
    setting: str = ""
    details: str = ""
    reference_filename: str | None = None
    width: int = 768
    height: int = 512
    length: int = 49
    fps: int = 24
    lang: str = "tr"
    platform: str = "instagram"
    llm_provider: str = LLM_PROVIDER


ALLOWED_SECRET_KEYS = {
    "openai_api_key",
    "anthropic_api_key",
    "fb_access_token",
    "linkedin_access_token",
    "youtube_access_token",
}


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
    if req.control_type != "none":
        img_bytes: bytes | None = None
        if req.reference_image:
            raw_b64 = req.reference_image.split(",", 1)[-1]
            try:
                img_bytes = base64.b64decode(raw_b64)
            except Exception as exc:
                raise HTTPException(
                    status_code=400, detail=f"Referans görsel geçersiz: {exc}"
                ) from exc
        elif req.reference_filename:
            ref_path = OUTPUTS_DIR / Path(req.reference_filename).name
            if not ref_path.is_file():
                raise HTTPException(status_code=404, detail="Seçili referans görsel bulunamadı.")
            img_bytes = ref_path.read_bytes()

        if img_bytes is not None:
            ref_name = await _comfy.upload_image_bytes(img_bytes)

    base_seed = req.seed if req.seed is not None else random.randint(0, 2**31)
    workflows = []
    for i in range(count):
        item_seed = base_seed + i
        if ref_name is not None and req.control_type == "img2img":
            wf = build_img2img_workflow(
                reference_image_name=ref_name,
                prompt=prompt,
                denoise=req.denoise,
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
        elif ref_name is not None:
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

    _latest_progress.update({"value": 0, "max": 100, "percent": 0, "stage": "loading"})
    try:
        results = [
            await _comfy.generate_image(wf, on_progress=_update_progress) for wf in workflows
        ]
    except ComfyUIError as exc:
        _latest_progress.update({"stage": "error"})
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    _latest_progress.update({"value": 100, "max": 100, "percent": 100, "stage": "done"})

    brand_cfg = db.get_settings()
    active_logo_name = Path(brand_cfg.get("active_logo", "eikairon_sample.png")).name
    candidate_logo = LOGOS_DIR / active_logo_name
    resolved_logo = candidate_logo if candidate_logo.is_file() else BRAND_LOGO_PATH
    created_items: list[dict[str, Any]] = []
    for paths in results:
        apply_brand_overlay(
            paths[0],
            title_text=req.overlay_title,
            logo_path=resolved_logo if req.apply_logo else None,
            font_path=brand_cfg.get("brand_font"),
            title_color=brand_cfg.get("brand_title_color", "#f8fafc"),
            bar_color=brand_cfg.get("brand_bar_color", "#0f172a"),
            logo_position=brand_cfg.get("brand_logo_position", "top-right"),  # type: ignore[arg-type]
            logo_scale=float(brand_cfg.get("brand_logo_scale", "0.16") or 0.16),
            logo_opacity=float(brand_cfg.get("brand_logo_opacity", "0.85") or 0.85),
            watermark_text=brand_cfg.get("brand_watermark_text", ""),
        )
        post_id = db.create_post(
            topic=req.topic,
            prompt=prompt,
            caption=caption,
            image_path=str(paths[0]),
            status="draft",
            platform=req.platform,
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


@api_router.post("/v1/video/generate")
async def api_generate_video(req: VideoGenerateRequest) -> dict[str, Any]:
    prompt, caption = build_prompt_and_caption(
        topic=req.topic,
        subject=req.subject,
        setting=req.setting,
        details=req.details,
        platform=req.platform,
        lang=req.lang,
    )
    prompt = await enhance_prompt_with_llm(prompt, provider_id=req.llm_provider)
    if not await ensure_comfyui_running():
        raise HTTPException(status_code=503, detail="ComfyUI motoru başlatılamadı.")

    ref_name: str | None = None
    if req.reference_filename:
        ref_path = OUTPUTS_DIR / Path(req.reference_filename).name
        if not ref_path.is_file():
            raise HTTPException(status_code=404, detail="Seçili referans görsel bulunamadı.")
        ref_name = await _comfy.upload_image_bytes(ref_path.read_bytes())

    workflow = build_ltx_video_workflow(
        prompt=prompt,
        reference_image_name=ref_name,
        width=req.width,
        height=req.height,
        length=req.length,
        fps=req.fps,
        steps=req.steps,
        seed=req.seed,
    )
    _latest_progress.update({"value": 0, "max": 100, "percent": 0, "stage": "loading"})
    try:
        paths = await _comfy.generate_image(workflow, on_progress=_update_progress)
    except ComfyUIError as exc:
        _latest_progress.update({"stage": "error"})
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    _latest_progress.update({"value": 100, "max": 100, "percent": 100, "stage": "done"})

    post_id = db.create_post(
        topic=req.topic or req.subject,
        prompt=prompt,
        caption=caption,
        image_path=str(paths[0]),
        status="draft",
        platform=req.platform,
    )
    return {"id": post_id, "prompt": prompt, "caption": caption, "video_path": str(paths[0])}


@api_router.post("/v1/director/produce")
async def api_director_produce(req: DirectorRequest) -> dict[str, Any]:
    if not await ensure_comfyui_running():
        raise HTTPException(status_code=503, detail="ComfyUI motoru başlatılamadı.")
    ref_name: str | None = None
    if req.reference_filename:
        ref_path = OUTPUTS_DIR / Path(req.reference_filename).name
        if not ref_path.is_file():
            raise HTTPException(status_code=404, detail="Seçili referans görsel bulunamadı.")
        ref_name = await _comfy.upload_image_bytes(ref_path.read_bytes())
    try:
        return await produce_autonomous_video(
            topic=req.topic,
            comfy_client=_comfy,
            lang=req.lang,
            platform=req.platform,
            llm_provider=req.llm_provider,
            setting=req.setting,
            details=req.details,
            reference_image_name=ref_name,
            width=req.width,
            height=req.height,
            length=req.length,
            fps=req.fps,
        )
    except ComfyUIError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@api_router.post("/posts/{post_id}/approve")
async def api_approve_post(post_id: int) -> dict[str, str]:
    db.update_post_status(post_id, status="queued")
    return {"status": "queued"}


@api_router.post("/posts/{post_id}/publish")
async def api_publish_post(post_id: int, req: PublishRequest) -> dict[str, str]:
    post = db.get_post(post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Gönderi bulunamadı.")
    cfg = db.get_settings()
    public_base = cfg.get("public_base_url", "").rstrip("/")
    img_path = Path(post["image_path"])
    img_url = f"{public_base}/outputs/{img_path.name}" if public_base else ""
    try:
        publisher = get_publisher(req.platform, cfg)
        media_id = await publisher.publish(img_path, post["caption"], image_url=img_url)
    except PublishError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    db.update_post_status(post_id, status="published", ig_media_id=media_id)
    return {"status": "published", "platform": req.platform, "media_id": media_id}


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
    cfg["fb_token_set"] = "true" if has_secret("fb_access_token") else "false"
    cfg["linkedin_token_set"] = "true" if has_secret("linkedin_access_token") else "false"
    cfg["youtube_token_set"] = "true" if has_secret("youtube_access_token") else "false"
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
            settings=cfg,
        )
    return await api_get_settings()


@api_router.get("/flows")
async def api_flows() -> list[dict[str, Any]]:
    cfg = db.get_settings()
    posts = db.list_posts()
    specs = [
        ("instagram", "Instagram", "", has_ig_token(cfg.get("ig_user_id", ""))),
        ("facebook", "Facebook", "fb_", has_secret("fb_access_token")),
        ("linkedin", "LinkedIn", "linkedin_", has_secret("linkedin_access_token")),
        ("youtube", "YouTube", "youtube_", has_secret("youtube_access_token")),
    ]
    flows: list[dict[str, Any]] = []
    for pid, label, prefix, connected in specs:
        p_posts = [p for p in posts if (p.get("platform") or "instagram") == pid]
        queued = [p for p in p_posts if p["status"] == "queued"]
        published = [p for p in p_posts if p["status"] == "published"]
        drafts = [p for p in p_posts if p["status"] == "draft"]
        flows.append(
            {
                "platform": pid,
                "label": label,
                "connected": connected,
                "auto_enabled": cfg.get(f"{prefix}auto_enabled", "false") == "true",
                "schedule_times": cfg.get(f"{prefix}schedule_times", ""),
                "auto_topic": cfg.get(f"{prefix}auto_topic", ""),
                "queued_count": len(queued),
                "published_count": len(published),
                "draft_count": len(drafts),
                "queued_items": [
                    {"id": p["id"], "image_path": p["image_path"], "topic": p["topic"]}
                    for p in queued[:4]
                ],
            }
        )
    return flows


@api_router.get("/progress")
async def api_progress() -> StreamingResponse:
    async def event_stream():
        last_sent = ""
        for _ in range(600):
            payload = json.dumps(_latest_progress)
            if payload != last_sent:
                yield f"data: {payload}\n\n"
                last_sent = payload
            if _latest_progress.get("stage") in ("done", "error"):
                break
            await asyncio.sleep(0.25)

    return StreamingResponse(event_stream(), media_type="text/event-stream")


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
    for key in ALLOWED_SECRET_KEYS:
        val = getattr(req, key, None)
        if val and val.strip():
            set_secret(key, val)
    return {
        "status": "saved",
        "openai_key_set": "true" if has_secret("openai_api_key") else "false",
        "anthropic_key_set": "true" if has_secret("anthropic_api_key") else "false",
        "fb_token_set": "true" if has_secret("fb_access_token") else "false",
        "linkedin_token_set": "true" if has_secret("linkedin_access_token") else "false",
        "youtube_token_set": "true" if has_secret("youtube_access_token") else "false",
    }


@api_router.delete("/settings/secrets/{secret_name}")
async def api_delete_secret(secret_name: str) -> dict[str, str]:
    if secret_name not in ALLOWED_SECRET_KEYS:
        raise HTTPException(status_code=400, detail="Geçersiz anahtar adı.")
    delete_secret(secret_name)
    return {"status": "deleted", "secret": secret_name}


@api_router.get("/brand/logos")
async def api_list_logos() -> dict[str, Any]:
    ensure_sample_logo(LOGOS_DIR)
    files = sorted(
        p.name
        for p in LOGOS_DIR.iterdir()
        if p.suffix.lower() in {".png", ".webp", ".jpg", ".jpeg"}
    )
    active = db.get_settings().get("active_logo", "eikairon_sample.png")
    return {"logos": files, "active_logo": active}


@api_router.post("/brand/logo")
async def api_upload_logo(file: UploadFile = File(...)) -> dict[str, str]:
    LOGOS_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = Path(file.filename or "logo.png").name
    if Path(safe_name).suffix.lower() not in {".png", ".webp", ".jpg", ".jpeg"}:
        raise HTTPException(status_code=400, detail="Yalnızca PNG, WebP veya JPG yüklenebilir.")
    dest = LOGOS_DIR / safe_name
    dest.write_bytes(await file.read())
    db.update_settings({"active_logo": safe_name})
    return {"status": "uploaded", "active_logo": safe_name}


@api_router.delete("/brand/logo/{filename}")
async def api_delete_logo(filename: str) -> dict[str, str]:
    safe_name = Path(filename).name
    target = LOGOS_DIR / safe_name
    if target.is_file():
        target.unlink()
    remaining = ensure_sample_logo(LOGOS_DIR)
    db.update_settings({"active_logo": remaining.name})
    return {"status": "deleted", "active_logo": remaining.name}


app.include_router(api_router)
