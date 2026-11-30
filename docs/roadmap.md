# Eikairon — Geliştirme Yol Haritası

> **Doğru anda görünen kare.**
> Tamamlanan maddeler `[x]`, devam edenler `[ ]` ile işaretlenir.
> Her maddenin altındaki **Brief** bloğu, uygulamayı devralacak geliştirici veya dil modeli içindir.

---

## Temel Fazlar

- [x] **Faz 1 — Çekirdek MVP:** ComfyUI + MCP + FastAPI + SQLite + APScheduler
- [x] **Faz 2 — Yapılandırılmış Bağlam:** Subject/Setting/Details + Otomatik TR→EN Çeviri + Şeffaf Prompt Önizleme
- [x] **Faz 3 — Brand Kit & GPU Profilleri:** Pillow logo/filigran/başlık, ComfyUI Otomatik Başlatma, `fast_turbo` / `studio_sdxl` profilleri, Prompt Enhancer
- [x] **Faz 4 — Batch & İçerik Takvimi:** Toplu görsel üretimi (Carousel modu, hook/hashtag setleri)
  > **Brief:** `POST /api/generate` endpoint'ine `batch_count: int = 1` parametresi ekle. `asyncio.gather` ile `_comfy.generate_image(workflow)` çağrılarını paralelleştir. Her görsel ayrı bir `posts` kaydı olarak `db.create_post` ile yazılsın. Arayüzde "Kaç adet üretilsin?" sayı girişi ekle.
- [ ] **Faz 5 — Çoklu Sosyal Medya Yayını & Paketleme:** `SocialPublisher` eklenti mimarisi (Instagram, Facebook, YouTube, LinkedIn) + Windows `.exe` (`Inno Setup`)
  > **Brief:** `src/social_studio/publishers.py` içinde `SocialPublisher` protokolü kur: `InstagramPublisher` (Meta Graph API), `FacebookPublisher` (Graph API `/{page_id}/photos`), `LinkedInPublisher` (UGC API) ve `YouTubePublisher` (Data API v3). Tüm platform token'ları `secrets_store.py` (`keyring`) ile yönetilsin. Galeri'ye platform seçmeli **"Şimdi Yayınla"** (`POST /api/posts/{id}/publish`) ekle. Paketleme için `launcher.py` + `pyinstaller` + `Inno Setup` installer oluştur.

---

## Profesyonel Standart — Mimari & Altyapı

- [x] **Monolitik `app.py` ayrıştırılacak**
  > **Brief:** `src/social_studio/app.py` içindeki `dashboard()` fonksiyonundaki ham HTML string'ini `templates/dashboard.html` dosyasına taşı. `fastapi.templating.Jinja2Templates` kullan: `templates = Jinja2Templates(directory="templates")` ve `return templates.TemplateResponse("dashboard.html", {"request": request})`. JavaScript kodunu `static/js/app.js`, CSS'i `static/css/style.css` dosyalarına ayır. `app.mount("/static", StaticFiles(directory="static"))` ekle.

- [x] **Platform uyumlu veri dizini**
  > **Brief:** `pyproject.toml`'a `platformdirs>=4.0.0` bağımlılığı ekle. `src/social_studio/db.py` içinde `DEFAULT_DB_PATH = Path("./social_studio.db")` satırını `from platformdirs import user_data_dir; DEFAULT_DB_PATH = Path(user_data_dir("SocialStudio", "SocialStudio")) / "social_studio.db"` ile değiştir. Aynı mantığı `app.py`'deki `OUTPUTS_DIR` için de uygula: `user_data_dir(...) / "outputs"`.

- [x] **Tek komutlu ortam kurulumu**
  > **Brief:** Proje kökünde `Makefile` oluştur. `make setup` hedefi şunu yapmalı: (1) `uv venv .venv && uv pip install -e ".[dev]"`, (2) `cd ComfyUI_engine && uv venv .venv --python 3.12 && uv pip install torch==2.11.0+cu128 ... && uv pip install -r requirements.txt`. `make dev` hedefi ise `start_comfyui.bat` ve `uvicorn` komutlarını arka arkaya başlatmalı. Windows'ta `Makefile` çalışmıyorsa `justfile` alternatifi de ekle.

- [x] **`.env` tabanlı konfigürasyon**
  > **Brief:** `pyproject.toml`'a `python-dotenv>=1.0.0` ekle. Proje kökünde `.env.example` oluştur: `COMFYUI_HOST=127.0.0.1`, `COMFYUI_PORT=8188`, `OUTPUTS_DIR=./outputs`, `BRAND_LOGO_PATH=./brand_logo.png`. `src/social_studio/app.py` ve `src/social_studio/comfy_launcher.py` dosyalarının tepesine `from dotenv import load_dotenv; load_dotenv()` ekle. Sabit string değerleri `os.getenv("COMFYUI_HOST", "127.0.0.1")` çağrılarıyla oku. `.env` dosyasını `.gitignore`'a ekle, yalnızca `.env.example` commit'lensin.

---

## Profesyonel Standart — Güvenlik & Gizlilik

- [x] **Instagram token şifreli saklanacak**
  > **Brief:** `pyproject.toml`'a `keyring>=25.0.0` ekle. `src/social_studio/db.py` içindeki `ig_access_token` alanını SQLite `settings` tablosundan kaldır (migration: `ALTER TABLE settings` ile silinebilir ya da değer boş bırakılır). `src/social_studio/instagram.py`'e `import keyring; TOKEN_SERVICE = "social_studio_ig"` ekle. Token okuma: `keyring.get_password(TOKEN_SERVICE, ig_user_id)`. Token yazma (ayar kaydında): `keyring.set_password(TOKEN_SERVICE, ig_user_id, token_value)`.

- [x] **Token API'e hiç taşınmayacak**
  > **Brief:** `src/social_studio/app.py` içindeki `SettingsUpdate` modelinden `ig_access_token` alanını kaldır. Arayüzdeki `ig_access_token` input'unu ayrı bir `POST /api/settings/token` endpoint'ine taşı; bu endpoint yalnızca `keyring.set_password(...)` çağırır, değeri DB'ye yazmaz. `GET /api/settings` cevabında token dönme; yalnızca token'ın varlığını belirten `"ig_token_set": true/false` döndür.

- [x] **API endpoint kimlik doğrulaması**
  > **Brief:** `pyproject.toml`'a bağımlılık ekleme; FastAPI'nin built-in `Security` modülü yeterli. `.env`'e `API_KEY=<rastgele uuid4>` ekle. `src/social_studio/app.py`'e `from fastapi.security.api_key import APIKeyHeader` ile bir `api_key_header = APIKeyHeader(name="X-API-Key")` dependency'si tanımla. `/api/` ile başlayan tüm endpoint'lere `Depends(verify_api_key)` ekle; `/` (dashboard) ve `/outputs` hariç.

- [x] **Web Arayüzünden Şifreli API Key & Token Yönetimi (Ekle/Kaldır)**
  > **Brief:** `src/social_studio/secrets_store.py` ile OpenAI/Claude API anahtarları da OS `keyring` kasasında tutulur. `POST /api/settings/secrets`, `DELETE /api/settings/secrets/{name}` ve `DELETE /api/settings/token` endpoint'leri ile kullanıcı web arayüzünden hem Instagram token'ını hem de AI anahtarlarını şifreli kaydedip tek tıkla kaldırabilir.

---

## Profesyonel Standart — Test & Kod Kalitesi

- [x] **Entegrasyon testleri**
  > **Brief:** `pyproject.toml` dev bağımlılıklarına `httpx>=0.27.0` ve `pytest-httpx>=0.30.0` ekle. `tests/test_api.py` dosyası oluştur. `httpx.AsyncClient(app=app, base_url="http://test")` ile FastAPI endpoint'lerini gerçek HTTP döngüsünde test et. ComfyUI çağrısını `pytest-httpx` ile mock'la: `httpx_mock.add_response(url="http://127.0.0.1:8188/prompt", json={...})`. `POST /api/generate`, `GET /api/posts`, `POST /api/posts/{id}/approve`, `DELETE /api/posts/{id}` için en az birer test yaz.

- [x] **Linting ve format araçları**
  > **Brief:** `pyproject.toml`'a `[tool.ruff]` ve `[tool.mypy]` bölümleri ekle. `ruff` için `select = ["E", "F", "I", "UP"]`, `line-length = 100`. `mypy` için `strict = true`, `python_version = "3.12"`. Dev bağımlılıklarına `ruff>=0.4.0`, `mypy>=1.10.0`, `pre-commit>=3.7.0` ekle. `.pre-commit-config.yaml` oluştur: `ruff --fix` ve `mypy src/` hook'larını tanımla. `make lint` hedefi ekle.

- [x] **Tip güvenli workflow builder**
  > **Brief:** `src/comfyui_mcp/workflows.py` içindeki `build_txt2img_workflow` fonksiyonunu yeniden yaz. Her node için `WorkflowNode = TypedDict("WorkflowNode", {"class_type": str, "inputs": dict[str, Any]})` tanımla. Node ID'lerini `"ksampler"`, `"checkpoint_loader"`, `"empty_latent"`, `"clip_positive"`, `"clip_negative"`, `"vae_decode"`, `"save_image"` gibi anlamlı string sabitlerle değiştir. Return tipi `dict[str, WorkflowNode]` olsun.

- [x] **`.gitignore`**
  > **Brief:** Proje kökünde `.gitignore` oluştur. Şu desenleri ekle: `__pycache__/`, `*.pyc`, `.venv/`, `ComfyUI_engine/.venv/`, `social_studio.db`, `outputs/`, `.env`, `*.egg-info/`, `.pytest_cache/`, `dist/`, `build/`. `ComfyUI_engine/models/checkpoints/` dizinini de ekle (model dosyaları commit'lenmemeli; `docs/` içine model indirme talimatı yaz).

- [x] **CHANGELOG & sürüm yönetimi**
  > **Brief:** Dev bağımlılıklarına `commitizen>=3.27.0` ekle. `pyproject.toml`'a `[tool.commitizen]` bölümü ekle: `name = "cz_conventional_commits"`, `version_provider = "pep621"`, `update_changelog_on_bump = true`. `CHANGELOG.md` dosyası oluştur (başlangıç için boş veya `cz changelog --unreleased-version 0.1.0` ile üret). `make bump` hedefi: `cz bump --changelog`.

---

## Profesyonel Standart — Görsel Kalite

- [x] **Fotoğrafçılık odaklı model yükseltme**
  > **Brief:** `src/social_studio/profiles.py` dosyasına yeni profiller ekle: `realvisxl` (`RealVisXL_V5.0_fp16.safetensors`, steps=30, sampler=`dpmpp_2m`, scheduler=`karras`, cfg=6.0) ve `juggernaut_xl` (`juggernautXL_v9.safetensors`, steps=35, cfg=7.0). Model dosyalarını `ComfyUI_engine/models/checkpoints/` altına indir (HuggingFace veya CivitAI). `app.py`'deki `<select id="profile_id">` dropdown'ına bu iki seçeneği ekle.

- [x] **ControlNet / IP-Adapter entegrasyonu**
  > **Brief:** `src/comfyui_mcp/workflows.py`'e `build_controlnet_workflow(reference_image_b64, control_type, ...)` fonksiyonu ekle. ComfyUI node grafına `ControlNetLoader`, `ControlNetApplyAdvanced`, `LoadImage` node'larını ekle. `GenerateRequest` modeline `reference_image: str | None = None` ve `control_type: str = "none"` alanları ekle. Arayüze dosya yükleme (`<input type="file">`) alanı ekle; görsel base64'e dönüştürülerek API'ye gönderilsin. ControlNet modelleri `ComfyUI_engine/models/controlnet/` altında bulunmalı.

- [x] **Upscale (çözünürlük artırma)**
  > **Brief:** `src/comfyui_mcp/workflows.py`'e `build_upscale_workflow(image_path, scale_factor=2)` fonksiyonu ekle. ComfyUI node grafına `UpscaleModelLoader` (`4x-UltraSharp.pth`) ve `ImageUpscaleWithModel` node'larını ekle. `src/social_studio/app.py`'deki `api_generate` fonksiyonunda görsel üretildikten sonra `apply_brand_overlay` öncesinde upscale adımını çağır. Upscale modeli `ComfyUI_engine/models/upscale_models/` altına indirilmeli.

- [x] **Brand Kit editörü**
  > **Brief:** `src/social_studio/image_ops.py` içindeki `apply_brand_overlay` fonksiyonuna şu parametreleri ekle: `font_path: str | None`, `title_color: tuple[int,int,int]`, `bar_color: tuple[int,int,int,int]`, `logo_position: Literal["top-right","top-left","bottom-right","bottom-left"]`, `logo_scale: float`. Bu değerleri `db.py`'deki `settings` tablosuna yeni key-value çiftleri olarak kaydet (`brand_font`, `brand_title_color`, `brand_logo_position` vb.). Arayüze "Marka Ayarları" kartı ekle; renk seçiciler (`<input type="color">`), pozisyon dropdown'ı ve önizleme butonu içersin.

---

## Profesyonel Standart — İçerik & Üretim Akışı

- [x] **Çok dil ve platform uyumlu caption**
  > **Brief:** `src/social_studio/prompt_gen.py` içindeki `build_prompt_and_caption` fonksiyonuna `platform: str = "instagram"` ve `lang: str = "tr"` parametreleri ekle. Platform × dil kombinasyonlarına göre farklı şablonlar tanımla: Instagram TR (mevcut emoji + hashtag şablonu), Instagram EN (İngilizce çevrilmiş), LinkedIn TR/EN (profesyonel ton, emoji yok, hashtag az). Caption oluşturmada `deep-translator` ile `raw_subject`'i hedef dile çevir.

- [x] **Batch üretim**
  > **Brief:** Faz 4 ile birlikte uygulanacak. `GenerateRequest` modeline `batch_count: int = 1` ekle. `api_generate` fonksiyonunda `asyncio.gather` ile paralel üretim yap. Her çıktı için ayrı `db.create_post` kaydı oluştur. Workflow'da her çalıştırmada `seed` değerini farklı üret (`random.randint` veya `seed + i`).

- [x] **Gelişmiş içerik takvimi**
  > **Brief:** `src/social_studio/scheduler.py` içindeki APScheduler konfigürasyonunu genişlet. `schedule_times` formatını `MON,WED,FRI@09:00,18:00` gibi gün+saat destekli hale getir. `pytz` ile timezone desteği ekle (`settings` tablosuna `timezone` key'i ekle, varsayılan `Europe/Istanbul`). Arayüze haftalık takvim görünümü ekle (7 gün × 24 saat grid); dolu slotlar yeşil, boş slotlar gri gösterilsin.

- [x] **Ollama / Çoklu LLM Prompt İyileştirici (Ollama, OpenAI, Claude)**
  > **Brief:** `src/social_studio/llm_providers.py` içinde `PromptEnhancerProvider` protokolü ile `OllamaProvider` (varsayılan, `http://127.0.0.1:11434`), `OpenAIProvider` ve `AnthropicProvider` (Claude) sınıfları tanımlandı. `enhance_prompt_with_llm` ağ/API hatasında mevcut kural tabanlı prompt'a otomatik fallback yapar. `.env` / `config.py` içinde `LLM_PROVIDER`, `OLLAMA_URL`, `OLLAMA_MODEL`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` ayarları bulunur; arayüzden seçilebilir.

- [x] **Eikairon Web Arayüzü Yeniden Tasarımı (v2 Studio UI)**
  > **Brief:** `templates/dashboard.html`, `static/css/style.css` ve `static/js/app.js` sıfırdan 4 sekmeli modern stüdyo arayüzüne (`Stüdyo`, `Galeri & Kuyruk`, `Takvim & Instagram`, `Brand Kit`) taşındı. `iconify` Lucide SVG ikonları, `GET /api/status` canlı ComfyUI/Ollama rozetleri, Lightbox galeri, 7 günlük takvim şeridi, canlı Brand Kit önizlemesi ve Toast bildirimleri eklendi.

- [x] **Gelişmiş Filigran (Logo Yükleme, Opaklık & Metin Filigranı)**
  > **Brief:** `Brand Kit` sekmesine `POST /api/brand/logo` ile PNG logo yükleme/kaldırma, `brand_logo_opacity` (`0.1–1.0`) ve `brand_watermark_text` ayarları ekle. `image_ops.py` içindeki `apply_brand_overlay` logo opaklığını ve köşe/çapraz metin filigranını uygulasın. Stüdyo'da `apply_logo` checkbox'ı ekle.

- [x] **Karakter / Yapı Devamlılığı (Tek Tıkla Referans Al + Img2Img)**
  > **Brief:** `workflows.py` içine `build_img2img_workflow` (`LoadImage` → `VAEEncode` → `KSampler(denoise=...)`) ekle. `GenerateRequest`'e `reference_filename` ve `denoise` alanları ekle. Canlı Sahne ve Galeri kartlarına **"Referans Al"** butonu koy; tıklandığında mevcut üretilen görsel dosya yüklemeye gerek kalmadan bir sonraki üretimde `ControlNet (Yapı)` veya `Img2Img (Karakter/Stil)` referansı olarak kullanılsın.

---

## Profesyonel Standart — Dağıtım & DevOps

- [x] **Windows `.exe` / installer**
  > **Brief:** Dev bağımlılıklarına `pyinstaller>=6.0.0` ekle. `social_studio.spec` dosyası oluştur: `Analysis` bloğunda `datas=[("templates", "templates"), ("static", "static")]` ekle, `hiddenimports=["social_studio", "comfyui_mcp"]` belirt. `pyinstaller social_studio.spec --distpath dist/` ile bundle üret. `installer/setup.iss` Inno Setup scripti oluştur: uygulama adı, versiyon, kurulum dizini (`%PROGRAMFILES%\SocialStudio`), başlat menüsü kısayolu ve `start_comfyui.bat` eşlikçisi dahil edilsin.

---

## Eikairon Video & Otonom Üretim Yol Haritası (v1.1 – v1.4)

- [x] **v1.1 — LTX-Video Motoru Entegrasyonu (Text-to-Video & Image-to-Video)**
  > **Brief:** `ltx-video-2b-v0.9.5.safetensors` ve `t5xxl_fp8_e4m3fn.safetensors` modellerini `ComfyUI_engine/models/` altına indir. `workflows.py` içine `build_ltx_video_workflow` (Text2Video ve `LTXVImgToVideo` destekli), `server.py` içine `generate_video` MCP aracı, `app.py` içine `POST /api/v1/video/generate` ve Stüdyo arayüzüne Video Üret seçeneği ekle.
- [x] **v1.2 — Ses, Altyazı ve Kurgu (Kokoro/Edge TTS + FFmpeg)**
  > **Brief:** Lokal TTS (`edge-tts` / `kokoro`) ile ses üretimi ve `imageio-ffmpeg` ile ham video + ses + Brand Kit logosunu tek `.mp4` dosyasında birleştiren `video_ops.py` şablon motoru.
- [x] **v1.3 — Otonom Yönetmen Ajanı (Ollama Director Agent)**
  > **Brief:** `director.py` içinde belirlenen konudan senaryo, seslendirme, LTX-Video ve FFmpeg MP4 birleştirmeyi uçtan uca yürüten otonom ajan + `POST /api/v1/director/produce`.
- [x] **v1.4 — Video Sosyal Medya Otomasyonu (Reels / Shorts / TikTok)**
  > **Brief:** Üretilen `.mp4` videoları `publishers.py` (YouTube Shorts, Instagram Reels, Facebook) ve zamanlayıcı üzerinden otomatik yayınlama.

---

## İlerideki / Belki Yapılacaklar

- [ ] **Frontend `.tsx` (React + Vite + TypeScript) Geçişi**
  > **Brief:** Arayüz çok kullanıcılı SaaS veya sürükle-bırak takvim/canvas editörüne büyüdüğünde `templates/` ve `static/js/` yapısını `frontend/` altında React + Vite + TypeScript (`.tsx`) projesine taşı; FastAPI yalnızca `/api/*` ve `frontend/dist` statik çıktısını sunsun.
