"""Daily scheduler for automatic image generation and Instagram publishing."""

import logging
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from comfyui_mcp.client import ComfyUIClient
from comfyui_mcp.workflows import build_txt2img_workflow
from social_studio import db
from social_studio.instagram import InstagramClient, InstagramError, get_ig_token
from social_studio.profiles import get_profile
from social_studio.prompt_gen import build_prompt_and_caption

logger = logging.getLogger(__name__)


async def run_scheduled_slot(
    db_path: Path = db.DEFAULT_DB_PATH,
    comfy_client: ComfyUIClient | None = None,
) -> None:
    """Execute one scheduled slot: publish next queued post or generate one."""
    settings = db.get_settings(db_path)
    if settings.get("auto_enabled", "false").lower() != "true":
        return

    post = db.get_next_queued_post(db_path)
    if post is None:
        topic = settings.get("auto_topic", "minimalist workspace aesthetic")
        prompt, caption = build_prompt_and_caption(topic)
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
            db_path=db_path,
        )
        post = {"id": post_id, "caption": caption, "image_path": str(paths[0])}

    ig_user_id = settings.get("ig_user_id", "")
    ig_token = get_ig_token(ig_user_id)
    public_base = settings.get("public_base_url", "").rstrip("/")

    if not ig_user_id or not ig_token or not public_base:
        db.update_post_status(
            post["id"],
            status="ready",
            error_message="Instagram credentials or public_base_url not configured.",
            db_path=db_path,
        )
        return

    filename = Path(post["image_path"]).name
    image_url = f"{public_base}/outputs/{filename}"
    ig = InstagramClient(ig_user_id, ig_token)
    try:
        media_id = await ig.publish_image_url(image_url, post["caption"])
        db.update_post_status(post["id"], status="published", ig_media_id=media_id, db_path=db_path)
    except InstagramError as exc:
        logger.error("Instagram publish failed: %s", exc)
        db.update_post_status(post["id"], status="failed", error_message=str(exc), db_path=db_path)


def _resolve_timezone(tz_name: str) -> ZoneInfo:
    try:
        return ZoneInfo(tz_name.strip() or "Europe/Istanbul")
    except ZoneInfoNotFoundError:
        return ZoneInfo("UTC")


def configure_scheduler(
    scheduler: AsyncIOScheduler,
    schedule_times: str,
    db_path: Path = db.DEFAULT_DB_PATH,
    timezone: str = "Europe/Istanbul",
) -> None:
    """Register cron jobs supporting '09:00,13:00' or 'MON,WED,FRI@09:00,18:00' formats."""
    scheduler.remove_all_jobs()
    tz = _resolve_timezone(timezone)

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
                kwargs={"db_path": db_path},
                id=f"slot_{block_idx}_{day_of_week}_{hour_str}_{minute_str}",
                replace_existing=True,
            )
