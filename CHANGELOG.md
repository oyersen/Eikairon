# Changelog — Eikairon

> Doğru anda görünen kare.

All notable changes to this project will be documented in this file.

## Unreleased

### Feat
- **director & video_ops (v1.2–v1.4)**: Add `video_ops.py` (`edge-tts` + `imageio-ffmpeg` MP4 composition with logo overlay), `director.py` autonomous pipeline (`produce_autonomous_video`), and `POST /api/v1/director/produce`.
- **video (v1.1)**: Add LTX-Video 2B (`ltx-video-2b-v0.9.5`) + `t5xxl_fp8` workflow (`build_ltx_video_workflow` Text2Video & `LTXVImgToVideo`), `generate_video` MCP tool, `POST /api/v1/video/generate`, and Stüdyo **Video Üret (LTX)** button.
- **packaging**: Add `launcher.py`, `eikairon.spec` (`PyInstaller`), and `installer/eikairon.iss` (`Inno Setup`) for single-click Windows `.exe` builds (`make build`).
- **publishers**: Add pluggable `SocialPublisher` architecture (`InstagramPublisher`, `FacebookPublisher`, `LinkedInPublisher`, `YouTubePublisher`) with keyring-backed token management and `POST /api/posts/{id}/publish`.
- **flows**: Add per-platform queues (`posts.platform`), independent per-platform scheduler rules (`fb_*`, `linkedin_*`), gallery platform selector, and dedicated **Akışlar & Kuyruk** (`GET /api/flows`) page.
- **watermark**: Multi-logo storage (`assets/logos/`), default transparent sample logo (`eikairon_sample.png`), quick sidebar selector, opacity & text watermark support (`image_ops`, `app`, `dashboard`).
- **continuity**: One-click **"Referans Al"** on generated frames and `build_img2img_workflow` (`VAEEncode` + `denoise`) for character/style preservation across generations.

### Fix & Hardening
- **llm_providers**: Release Ollama VRAM immediately after prompt generation (`keep_alive: 0`) to prevent 8 GB VRAM contention with ComfyUI, and strip wrapper prefixes/quotes from LLM responses.
- **client**: Increase ComfyUI WebSocket timeout to `300s` and append a short UUID suffix to downloaded filenames to prevent overwrites.
- **app**: Execute batch image generations sequentially on single-GPU setups to avoid queue timeouts.
- **scheduler**: Use `studio_sdxl` (1024×1024) profile instead of 512px turbo defaults for automated slots.

## v0.1.0

### Feat
- **comfyui_mcp**: Local ComfyUI MCP server with typed workflow builder (`txt2img`, `upscale`, `controlnet`).
- **social_studio**: FastAPI web studio with Jinja2 templates, SQLite storage, and APScheduler (`zoneinfo` + day-of-week support).
- **visual_quality**: `RealVisXL V5.0`, `Juggernaut XL v9`, `4x-UltraSharp` 2x upscale, ControlNet Canny, and configurable Brand Kit editor.
- **ai_prompting**: Pluggable LLM prompt enhancer (`Ollama` default, `OpenAI`, `Anthropic Claude`) + multi-language/platform captions.
- **security**: OS keyring encrypted Instagram token storage and optional `X-API-Key` endpoint authentication.
