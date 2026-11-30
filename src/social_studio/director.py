"""Autonomous Director Agent: script -> TTS -> LTX-Video -> FFmpeg MP4 composition."""

from pathlib import Path
from typing import Any

from comfyui_mcp.client import ComfyUIClient
from comfyui_mcp.workflows import build_ltx_video_workflow
from social_studio import db
from social_studio.config import LOGOS_DIR, OUTPUTS_DIR
from social_studio.llm_providers import enhance_prompt_with_llm
from social_studio.prompt_gen import build_prompt_and_caption
from social_studio.video_ops import compose_video_mp4, synthesize_speech


async def produce_autonomous_video(
    topic: str,
    comfy_client: ComfyUIClient,
    lang: str = "tr",
    platform: str = "instagram",
    llm_provider: str = "ollama",
    setting: str = "",
    details: str = "",
    reference_image_name: str | None = None,
    width: int = 768,
    height: int = 512,
    length: int = 49,
    fps: int = 24,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Generate script, speech, LTX-Video clip, and final branded MP4 autonomously."""
    base_prompt, caption = build_prompt_and_caption(
        topic=topic,
        subject=topic,
        setting=setting,
        details=details,
        platform=platform,
        lang=lang,
    )
    visual_prompt = await enhance_prompt_with_llm(base_prompt, provider_id=llm_provider)

    voice_script = (
        f"{topic}. Detayları ve kaliteyi yakından keşfedin."
        if lang == "tr"
        else f"{topic}. Discover the details and craftsmanship up close."
    )

    wf = build_ltx_video_workflow(
        prompt=visual_prompt,
        reference_image_name=reference_image_name,
        width=width,
        height=height,
        length=length,
        fps=fps,
    )
    raw_paths = await comfy_client.generate_image(wf)
    raw_video = raw_paths[0]

    stem = raw_video.stem
    audio_path = OUTPUTS_DIR / f"{stem}_voice.mp3"
    final_mp4 = OUTPUTS_DIR / f"{stem}_final.mp4"

    await synthesize_speech(voice_script, audio_path, lang=lang)

    cfg = db.get_settings(db_path)
    active_logo = Path(cfg.get("active_logo", "eikairon_sample.png")).name
    logo_path = LOGOS_DIR / active_logo
    compose_video_mp4(
        source_path=raw_video,
        output_mp4=final_mp4,
        audio_path=audio_path,
        logo_path=logo_path if logo_path.is_file() else None,
        fps=fps,
    )

    post_id = db.create_post(
        topic=topic,
        prompt=visual_prompt,
        caption=caption,
        image_path=str(final_mp4),
        status="queued",
        platform=platform,
        db_path=db_path,
    )
    return {
        "id": post_id,
        "topic": topic,
        "prompt": visual_prompt,
        "caption": caption,
        "video_path": str(final_mp4),
        "status": "queued",
    }
