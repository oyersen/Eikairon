"""Unit tests for social_studio modules."""

from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from social_studio import db
from social_studio.image_ops import apply_brand_overlay
from social_studio.profiles import get_profile
from social_studio.prompt_gen import build_prompt_and_caption
from social_studio.scheduler import run_scheduled_slot


def test_db_init_and_post_lifecycle(tmp_path: Path):
    db_file = tmp_path / "test.db"
    db.init_db(db_file)

    post_id = db.create_post(
        topic="neon cat",
        prompt="neon cat, cinematic",
        caption="Neon Cat #AIArt",
        image_path="outputs/cat.png",
        db_path=db_file,
    )
    assert post_id == 1

    queued = db.get_next_queued_post(db_file)
    assert queued is not None
    assert queued["topic"] == "neon cat"

    db.update_post_status(post_id, "published", ig_media_id="ig_123", db_path=db_file)
    assert db.get_next_queued_post(db_file) is None


def test_build_prompt_and_caption():
    prompt, caption = build_prompt_and_caption(
        "minimalist desk",
        shot_type="product",
        lens="85mm",
        lighting="golden_hour",
        film_style="kodak_portra",
    )
    assert "minimalist desk" in prompt
    assert "85mm" in prompt
    assert "golden hour" in prompt
    assert "Kodak Portra 400" in prompt
    assert "#MinimalistDesk" in caption


@pytest.mark.asyncio
async def test_run_scheduled_slot_publishes_queued_post(tmp_path: Path):
    db_file = tmp_path / "sched.db"
    db.init_db(db_file)
    db.update_settings(
        {
            "auto_enabled": "true",
            "ig_user_id": "12345",
            "ig_access_token": "tok_abc",
            "public_base_url": "https://example.ngrok.io",
        },
        db_path=db_file,
    )
    post_id = db.create_post(
        topic="coffee",
        prompt="coffee, warm light",
        caption="Morning coffee",
        image_path="outputs/coffee.png",
        db_path=db_file,
    )

    with (
        patch("social_studio.publishers.get_ig_token", return_value="tok_abc"),
        patch(
            "social_studio.instagram.InstagramClient.publish_image_url",
            new_callable=AsyncMock,
        ) as mock_pub,
    ):
        mock_pub.return_value = "media_999"
        await run_scheduled_slot(db_path=db_file)

    posts = db.list_posts(db_file)
    assert posts[0]["id"] == post_id
    assert posts[0]["status"] == "published"
    assert posts[0]["ig_media_id"] == "media_999"


def test_apply_brand_overlay_adds_title_and_logo(tmp_path: Path):
    from PIL import Image

    img_path = tmp_path / "sample.png"
    logo_path = tmp_path / "logo.png"
    Image.new("RGB", (512, 512), color=(30, 40, 50)).save(img_path)
    Image.new("RGBA", (100, 50), color=(255, 255, 255, 200)).save(logo_path)

    out = apply_brand_overlay(
        img_path,
        title_text="Yeni Koleksiyon",
        logo_path=logo_path,
        title_color="#ffdd00",
        bar_color="#112233",
        logo_position="bottom-left",
        logo_scale=0.20,
        logo_opacity=0.6,
        watermark_text="@eikairon",
    )
    assert out == img_path
    with Image.open(out) as res:
        assert res.size == (512, 512)


def test_ensure_sample_logo_creates_png(tmp_path: Path):
    from social_studio.image_ops import ensure_sample_logo

    logo = ensure_sample_logo(tmp_path)
    assert logo.is_file()
    assert logo.name == "eikairon_sample.png"


def test_quality_profiles_exist():
    realvis = get_profile("realvisxl")
    assert realvis.checkpoint == "RealVisXL_V5.0_fp16.safetensors"
    assert realvis.steps == 30

    jugg = get_profile("juggernaut_xl")
    assert jugg.checkpoint == "Juggernaut-XL_v9_RunDiffusionPhoto_v2.safetensors"
    assert jugg.steps == 35


def test_multilang_platform_captions():
    _, li_tr = build_prompt_and_caption("kahve", platform="linkedin", lang="tr")
    assert "görsel tasarım" in li_tr
    assert "#GorselTasarim" in li_tr

    _, li_en = build_prompt_and_caption("coffee", platform="linkedin", lang="en")
    assert "creative direction" in li_en
    assert "#CreativeDirection" in li_en

    _, ig_en = build_prompt_and_caption("coffee", platform="instagram", lang="en")
    assert "Save this post" in ig_en


def test_configure_scheduler_day_and_timezone():
    from apscheduler.schedulers.asyncio import AsyncIOScheduler

    from social_studio.scheduler import configure_scheduler

    sched = AsyncIOScheduler()
    configure_scheduler(sched, "MON,WED,FRI@09:00,18:00", timezone="Europe/Istanbul")
    jobs = sched.get_jobs()
    assert len(jobs) == 2
    assert str(jobs[0].trigger.timezone) == "Europe/Istanbul"


@pytest.mark.asyncio
async def test_llm_providers_and_fallback():
    from social_studio.llm_providers import (
        AnthropicProvider,
        OllamaProvider,
        OpenAIProvider,
        enhance_prompt_with_llm,
        get_llm_provider,
    )

    assert get_llm_provider("none") is None
    assert isinstance(get_llm_provider("ollama"), OllamaProvider)
    assert isinstance(get_llm_provider("openai", api_key="sk-test"), OpenAIProvider)
    assert isinstance(get_llm_provider("claude", api_key="ant-test"), AnthropicProvider)

    with patch.object(
        OllamaProvider,
        "enhance",
        new_callable=AsyncMock,
        return_value="cinematic luxury watch, 85mm",
    ):
        res = await enhance_prompt_with_llm("luxury watch", provider_id="ollama")
        assert res == "cinematic luxury watch, 85mm"

    with patch.object(
        OllamaProvider, "enhance", new_callable=AsyncMock, side_effect=RuntimeError("offline")
    ):
        fallback = await enhance_prompt_with_llm("luxury watch", provider_id="ollama")
        assert fallback == "luxury watch"

    from social_studio.llm_providers import _clean_llm_prompt

    assert _clean_llm_prompt('Prompt: "a cozy desk, warm light"') == "a cozy desk, warm light"
