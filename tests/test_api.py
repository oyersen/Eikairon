"""Integration tests for Social Studio FastAPI endpoints and templates."""

import base64
import io
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from PIL import Image

from social_studio import db
from social_studio.app import app


def _make_png_data_url() -> str:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(120, 140, 160)).save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


@pytest.fixture
def isolated_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    test_db = tmp_path / "api_test.db"
    monkeypatch.setattr(db, "DEFAULT_DB_PATH", test_db)
    db.init_db(test_db)
    return test_db


@pytest.fixture(autouse=True)
def mock_llm_enhancer():
    with patch(
        "social_studio.app.enhance_prompt_with_llm",
        new_callable=AsyncMock,
        side_effect=lambda p, **_: p,
    ):
        yield


@pytest.mark.asyncio
async def test_dashboard_and_static_assets_served(isolated_db: Path):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/")
        assert res.status_code == 200
        assert "Eikairon" in res.text
        assert "/static/js/app.js" in res.text

        css = await client.get("/static/css/style.css")
        assert css.status_code == 200

        js = await client.get("/static/js/app.js")
        assert js.status_code == 200


@pytest.mark.asyncio
async def test_settings_brand_kit_roundtrip(isolated_db: Path):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post(
            "/api/settings",
            json={
                "brand_title_color": "#ffaa00",
                "brand_bar_color": "#101010",
                "brand_logo_position": "bottom-left",
                "brand_logo_scale": "0.22",
            },
        )
        assert res.status_code == 200
        data = res.json()
        assert data["brand_title_color"] == "#ffaa00"
        assert data["brand_logo_position"] == "bottom-left"
        assert data["brand_logo_scale"] == "0.22"


@pytest.mark.asyncio
async def test_generate_upscale_and_post_lifecycle(isolated_db: Path, tmp_path: Path):
    fake_out = tmp_path / "gen.png"
    Image.new("RGB", (256, 256), color=(20, 30, 40)).save(fake_out)

    with (
        patch(
            "social_studio.app.ensure_comfyui_running", new_callable=AsyncMock, return_value=True
        ),
        patch(
            "social_studio.app._comfy.generate_image",
            new_callable=AsyncMock,
            return_value=[fake_out],
        ) as mock_gen,
    ):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            gen_res = await client.post(
                "/api/generate",
                json={
                    "subject": "espresso cup",
                    "profile_id": "realvisxl",
                    "upscale": True,
                    "overlay_title": "Morning Roast",
                },
            )
            assert gen_res.status_code == 200
            post_id = gen_res.json()["id"]
            assert "upscale_loader" in mock_gen.call_args[0][0]

            posts = (await client.get("/api/posts")).json()
            assert len(posts) == 1
            assert posts[0]["status"] == "draft"

            approve = await client.post(f"/api/posts/{post_id}/approve")
            assert approve.status_code == 200
            assert approve.json()["status"] == "queued"

            deleted = await client.delete(f"/api/posts/{post_id}")
            assert deleted.status_code == 200
            assert (await client.get("/api/posts")).json() == []


@pytest.mark.asyncio
async def test_generate_controlnet_canny_flow(isolated_db: Path, tmp_path: Path):
    fake_out = tmp_path / "cn_out.png"
    Image.new("RGB", (256, 256), color=(50, 60, 70)).save(fake_out)

    with (
        patch(
            "social_studio.app.ensure_comfyui_running", new_callable=AsyncMock, return_value=True
        ),
        patch(
            "social_studio.app._comfy.upload_image_bytes",
            new_callable=AsyncMock,
            return_value="ref_01.png",
        ) as mock_up,
        patch(
            "social_studio.app._comfy.generate_image",
            new_callable=AsyncMock,
            return_value=[fake_out],
        ) as mock_gen,
    ):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.post(
                "/api/generate",
                json={
                    "subject": "minimalist watch",
                    "profile_id": "juggernaut_xl",
                    "control_type": "canny",
                    "reference_image": _make_png_data_url(),
                },
            )
            assert res.status_code == 200
            mock_up.assert_awaited_once()
            workflow = mock_gen.call_args[0][0]
            assert "controlnet_apply" in workflow
            assert workflow["load_image"]["inputs"]["image"] == "ref_01.png"


@pytest.mark.asyncio
async def test_batch_generate_creates_multiple_posts(isolated_db: Path, tmp_path: Path):
    outs = []
    for i in range(3):
        p = tmp_path / f"batch_{i}.png"
        Image.new("RGB", (128, 128), color=(i * 40, 20, 30)).save(p)
        outs.append([p])

    with (
        patch(
            "social_studio.app.ensure_comfyui_running", new_callable=AsyncMock, return_value=True
        ),
        patch(
            "social_studio.app._comfy.generate_image", new_callable=AsyncMock, side_effect=outs
        ) as mock_gen,
    ):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.post(
                "/api/generate",
                json={
                    "subject": "artisan bread",
                    "batch_count": 3,
                    "platform": "linkedin",
                    "lang": "en",
                    "seed": 100,
                },
            )
            assert res.status_code == 200
            data = res.json()
            assert data["count"] == 3
            assert len(data["items"]) == 3
            assert mock_gen.await_count == 3
            assert len((await client.get("/api/posts")).json()) == 3


@pytest.mark.asyncio
async def test_token_saved_to_keyring_and_api_key_enforced(
    isolated_db: Path, monkeypatch: pytest.MonkeyPatch
):
    from social_studio import config

    with (
        patch("social_studio.app.set_ig_token") as mock_set_tok,
        patch("social_studio.app.has_ig_token", return_value=True),
    ):
        monkeypatch.setattr(config, "SOCIAL_STUDIO_API_KEY", "secret-123")
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            unauth = await client.get("/api/settings")
            assert unauth.status_code == 401

            headers = {"X-API-Key": "secret-123"}
            tok_res = await client.post(
                "/api/settings/token",
                headers=headers,
                json={"ig_user_id": "u_99", "ig_access_token": "tok_xyz"},
            )
            assert tok_res.status_code == 200
            mock_set_tok.assert_called_once_with("u_99", "tok_xyz")

            settings_res = await client.get("/api/settings", headers=headers)
            assert settings_res.status_code == 200
            body = settings_res.json()
            assert "ig_access_token" not in body
            assert body["ig_token_set"] == "true"


@pytest.mark.asyncio
async def test_api_status_endpoint(isolated_db: Path):
    with patch("social_studio.app.is_comfyui_running", new_callable=AsyncMock, return_value=True):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.get("/api/status")
            assert res.status_code == 200
            data = res.json()
            assert data["comfyui"] is True
            assert isinstance(data["ollama"], bool)


@pytest.mark.asyncio
async def test_secrets_crud_and_token_delete(isolated_db: Path):
    with (
        patch("social_studio.app.set_secret") as mock_set,
        patch("social_studio.app.delete_secret") as mock_del,
        patch("social_studio.app.has_secret", return_value=True),
        patch("social_studio.app.delete_ig_token") as mock_del_tok,
    ):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.post(
                "/api/settings/secrets",
                json={"openai_api_key": "sk-123", "anthropic_api_key": "ant-456"},
            )
            assert res.status_code == 200
            assert mock_set.call_count == 2

            del_res = await client.delete("/api/settings/secrets/openai_api_key")
            assert del_res.status_code == 200
            mock_del.assert_called_once_with("openai_api_key")

            bad_del = await client.delete("/api/settings/secrets/invalid_key")
            assert bad_del.status_code == 400

            tok_del = await client.delete("/api/settings/token")
            assert tok_del.status_code == 200
            mock_del_tok.assert_called_once()


@pytest.mark.asyncio
async def test_brand_logos_upload_list_delete(
    isolated_db: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    from social_studio import app as app_mod

    logos_tmp = tmp_path / "logos"
    monkeypatch.setattr(app_mod, "LOGOS_DIR", logos_tmp)

    buf = io.BytesIO()
    Image.new("RGBA", (64, 64), color=(255, 0, 0, 200)).save(buf, format="PNG")

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        lst = await client.get("/api/brand/logos")
        assert lst.status_code == 200
        assert "eikairon_sample.png" in lst.json()["logos"]

        up = await client.post(
            "/api/brand/logo",
            files={"file": ("custom_mark.png", buf.getvalue(), "image/png")},
        )
        assert up.status_code == 200
        assert up.json()["active_logo"] == "custom_mark.png"

        d = await client.delete("/api/brand/logo/custom_mark.png")
        assert d.status_code == 200
        assert d.json()["active_logo"] == "eikairon_sample.png"


@pytest.mark.asyncio
async def test_generate_img2img_from_existing_output(
    isolated_db: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    from social_studio import app as app_mod

    out_dir = tmp_path / "outputs"
    out_dir.mkdir(parents=True, exist_ok=True)
    ref_file = out_dir / "prev_frame.png"
    Image.new("RGB", (128, 128), color=(90, 90, 90)).save(ref_file)
    monkeypatch.setattr(app_mod, "OUTPUTS_DIR", out_dir)

    gen_out = out_dir / "next_frame.png"
    Image.new("RGB", (128, 128), color=(100, 110, 120)).save(gen_out)

    with (
        patch(
            "social_studio.app.ensure_comfyui_running", new_callable=AsyncMock, return_value=True
        ),
        patch(
            "social_studio.app._comfy.upload_image_bytes",
            new_callable=AsyncMock,
            return_value="uploaded_prev.png",
        ) as mock_up,
        patch(
            "social_studio.app._comfy.generate_image",
            new_callable=AsyncMock,
            return_value=[gen_out],
        ) as mock_gen,
    ):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.post(
                "/api/generate",
                json={
                    "subject": "same character in library",
                    "control_type": "img2img",
                    "reference_filename": "prev_frame.png",
                    "denoise": 0.45,
                },
            )
            assert res.status_code == 200
            mock_up.assert_awaited_once()
            wf = mock_gen.call_args[0][0]
            assert "vae_encode" in wf
            assert wf["ksampler"]["inputs"]["denoise"] == 0.45


@pytest.mark.asyncio
async def test_publish_post_multi_platform(isolated_db: Path, tmp_path: Path):
    img = tmp_path / "pub.png"
    Image.new("RGB", (64, 64), color=(10, 20, 30)).save(img)
    post_id = db.create_post(
        topic="launch",
        prompt="launch shot",
        caption="Hello World",
        image_path=str(img),
        status="draft",
        db_path=isolated_db,
    )

    mock_pub = AsyncMock()
    mock_pub.publish.return_value = "fb_post_123"

    with patch("social_studio.app.get_publisher", return_value=mock_pub):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.post(
                f"/api/posts/{post_id}/publish",
                json={"platform": "facebook"},
            )
            assert res.status_code == 200
            data = res.json()
            assert data["status"] == "published"
            assert data["platform"] == "facebook"
            assert data["media_id"] == "fb_post_123"


@pytest.mark.asyncio
async def test_get_flows_returns_all_platforms(isolated_db: Path):
    db.create_post(
        topic="fb topic",
        prompt="fb prompt",
        caption="fb cap",
        image_path="outputs/fb.png",
        status="queued",
        platform="facebook",
        db_path=isolated_db,
    )
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/api/flows")
        assert res.status_code == 200
        flows = {f["platform"]: f for f in res.json()}
        assert set(flows.keys()) == {"instagram", "facebook", "linkedin", "youtube"}
        assert flows["facebook"]["queued_count"] == 1


@pytest.mark.asyncio
async def test_api_generate_video_endpoint(isolated_db: Path, tmp_path: Path):
    fake_vid = tmp_path / "clip.webp"
    fake_vid.write_bytes(b"RIFF....WEBP")

    with (
        patch(
            "social_studio.app.ensure_comfyui_running", new_callable=AsyncMock, return_value=True
        ),
        patch(
            "social_studio.app._comfy.generate_image",
            new_callable=AsyncMock,
            return_value=[fake_vid],
        ) as mock_gen,
    ):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.post(
                "/api/v1/video/generate",
                json={"subject": "flying drone", "length": 49, "fps": 24},
            )
            assert res.status_code == 200
            data = res.json()
            assert data["video_path"].endswith("clip.webp")
            wf = mock_gen.call_args[0][0]
            assert wf["save_video"]["class_type"] == "SaveAnimatedWEBP"


@pytest.mark.asyncio
async def test_director_produce_autonomous_video(isolated_db: Path, tmp_path: Path):
    fake_mp4 = tmp_path / "final.mp4"
    fake_mp4.write_bytes(b"\x00\x00\x00\x18ftypmp42")

    with (
        patch(
            "social_studio.app.ensure_comfyui_running", new_callable=AsyncMock, return_value=True
        ),
        patch(
            "social_studio.app.produce_autonomous_video",
            new_callable=AsyncMock,
            return_value={
                "id": 99,
                "topic": "Kablosuz Kulaklık",
                "prompt": "studio headphones",
                "caption": "Kablosuz Kulaklık",
                "video_path": str(fake_mp4),
                "status": "queued",
            },
        ) as mock_dir,
    ):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.post(
                "/api/v1/director/produce",
                json={"topic": "Kablosuz Kulaklık", "lang": "tr", "platform": "instagram"},
            )
            assert res.status_code == 200
            assert res.json()["status"] == "queued"
            mock_dir.assert_awaited_once()


@pytest.mark.asyncio
async def test_api_progress_sse_stream(isolated_db: Path):
    from social_studio import app as app_mod

    app_mod._latest_progress.update({"value": 25, "max": 25, "percent": 100, "stage": "done"})
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/api/progress")
        assert res.status_code == 200
        assert "data:" in res.text
        assert '"percent": 100' in res.text
