"""Multi-platform scheduler for automatic image generation and social publishing."""

import logging
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from comfyui_mcp.client import ComfyUIClient
from comfyui_mcp.workflows import build_txt2img_workflow
from social_studio import db
from social_studio.profiles import get_profile
from social_studio.prompt_gen import build_prompt_and_caption
from social_studio.publishers import PublishError, get_publisher

logger = logging.getLogger(__name__)

PLATFORM_SETTING_PREFIX = {
    "instagram": "",
    "facebook": "fb_",
    "linkedin": "linkedin_",
}


def _platform_setting(settings: dict[str, str], platform: str, key: str, default: str = "") -> str:
    prefix = PLATFORM_SETTING_PREFIX.get(platform, f"{platform}_")
    return settings.get(f"{prefix}{key}", settings.get(key, default))


async def run_scheduled_slot(
    db_path: Path = db.DEFAULT_DB_PATH,
    comfy_client: ComfyUIClient | None = None,
    platform: str = "instagram",
) -> None:
    """Execute one scheduled slot for the target platform."""
    settings = db.get_settings(db_path)
    enabled = _platform_setting(settings, platform, "auto_enabled", "false")
    if enabled.lower() != "true":
        return

    post = db.get_next_queued_post(db_path, platform=platform)
    if post is None:
        topic = (
            _platform_setting(settings, platform, "auto_topic")
            or settings.get("auto_topic")
            or "minimalist workspace aesthetic"
        )
        prompt, caption = build_prompt_and_caption(topic, platform=platform)
        prof = get_profile("studio_sdxl")
        client = comfy_client or ComfyUIClient()
        wf = build_txt2img_workflow(
            prompt=prompt,
            checkpoint=prof.checkpoint,
            width=1024,
            height=1024,
            steps=prof.steps,
            cfg=prof.cfg,
            sampler_name=prof.sampler_name,
            scheduler=prof.scheduler,
        )
        paths = await client.generate_image(wf)
        post_id = db.create_post(
            topic=topic,
            prompt=prompt,
            caption=caption,
            image_path=str(paths[0]),
            status="queued",
            platform=platform,
            db_path=db_path,
        )
        post = {"id": post_id, "caption": caption, "image_path": str(paths[0])}

    img_path = Path(post["image_path"])
    public_base = settings.get("public_base_url", "").rstrip("/")
    image_url = f"{public_base}/outputs/{img_path.name}" if public_base else ""

    try:
        publisher = get_publisher(platform, settings)
        media_id = await publisher.publish(img_path, post["caption"], image_url=image_url)
        db.update_post_status(post["id"], status="published", ig_media_id=media_id, db_path=db_path)
    except PublishError as exc:
        logger.error("%s publish failed: %s", platform, exc)
        status = "ready" if "credentials" in str(exc) or "tanımlı değil" in str(exc) else "failed"
        db.update_post_status(post["id"], status=status, error_message=str(exc), db_path=db_path)


def _resolve_timezone(tz_name: str) -> ZoneInfo:
    try:
        return ZoneInfo(tz_name.strip() or "Europe/Istanbul")
    except ZoneInfoNotFoundError:
        return ZoneInfo("UTC")


def _schedule_platform_jobs(
    scheduler: AsyncIOScheduler,
    schedule_times: str,
    platform: str,
    tz: ZoneInfo,
    db_path: Path,
) -> None:
    for block_idx, block in enumerate(schedule_times.split(";")):
        cleaned_block = block.strip()
        if not cleaned_block:
            continue
        if "@" in cleaned_block:
            days_part, times_part = cleaned_block.split("@", 1)
            day_of_week = days_part.strip().lower() or "*"
        else:
            day_of_week = "*"
            times_part = cleaned_block

        for raw_time in times_part.split(","):
            t = raw_time.strip()
            if ":" not in t:
                continue
            hour_str, minute_str = t.split(":", 1)
            scheduler.add_job(
                run_scheduled_slot,
                CronTrigger(
                    day_of_week=day_of_week,
                    hour=int(hour_str),
                    minute=int(minute_str),
                    timezone=tz,
                ),
                kwargs={"db_path": db_path, "platform": platform},
                id=f"slot_{platform}_{block_idx}_{day_of_week}_{hour_str}_{minute_str}",
                replace_existing=True,
            )


def configure_scheduler(
    scheduler: AsyncIOScheduler,
    schedule_times: str,
    db_path: Path = db.DEFAULT_DB_PATH,
    timezone: str = "Europe/Istanbul",
    settings: dict[str, str] | None = None,
) -> None:
    """Register per-platform cron jobs supporting '09:00,13:00' or 'MON,WED@09:00'."""
    scheduler.remove_all_jobs()
    tz = _resolve_timezone(timezone)
    _schedule_platform_jobs(scheduler, schedule_times, "instagram", tz, db_path)

    if settings:
        if settings.get("fb_schedule_times"):
            _schedule_platform_jobs(
                scheduler, settings["fb_schedule_times"], "facebook", tz, db_path
            )
        if settings.get("linkedin_schedule_times"):
            _schedule_platform_jobs(
                scheduler, settings["linkedin_schedule_times"], "linkedin", tz, db_path
            )
