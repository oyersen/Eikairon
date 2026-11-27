# Eikairon

> **Doğru anda görünen kare.**

NVIDIA GPU üzerinde yerel, ücretsiz ve sınırsız yapay zekâ görsel üretimi ile sosyal medya içerik otomasyonunu birleştiren web stüdyosu ve MCP sunucusu.

## Gereksinimler

- Windows 10/11
- NVIDIA GPU (minimum 8 GB VRAM önerilir; test edilen: RTX 5050 8151 MiB)
- `uv` paket yöneticisi ve Python 3.12+

## Hızlı Başlangıç

1. **ComfyUI Motorunu Başlatın** (`127.0.0.1:8188`):
   ```powershell
   .\start_comfyui.bat
   ```
2. **Social Studio Web Arayüzünü Başlatın** (`127.0.0.1:8000`):
   ```powershell
   .\.venv\Scripts\uvicorn social_studio.app:app --host 127.0.0.1 --port 8000
   ```
3. Tarayıcıdan `http://127.0.0.1:8000` adresini açın.

## Testler

```powershell
.\.venv\Scripts\pytest -v
```

## Dokümantasyon

- [Sistem Mimarisi](docs/architecture.md) — Bileşenler, ortam izolasyonu ve modül sorumlulukları (Mimar & Yazılımcı)
- [Görsel Sanat ve Tasarım Rehberi](docs/visual-art-guide.md) — Kalite profilleri, prompt yapısı ve Brand Kit (Görsel Sanat Editörü & Tasarımcı)
- [Geliştirme Yol Haritası](docs/roadmap.md) — Tamamlanan ve planlanan fazlar
