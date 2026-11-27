# Eikairon — Sistem Mimarisi

> **Doğru anda görünen kare.**

Bu doküman, Eikairon projesinin teknik bileşenlerini, ortam izolasyonunu ve veri akışını açıklar.

## Bileşenler

| Bileşen | Konum | Port | Görev |
| :--- | :--- | :--- | :--- |
| **ComfyUI Engine** | `ComfyUI_engine/` | `127.0.0.1:8188` | CUDA 12.8 destekli görsel üretim motoru |
| **MCP Server** | `src/comfyui_mcp/` | stdio (MCP) | AI ajanlarının ComfyUI'ı araç olarak kullanmasını sağlar |
| **Social Studio** | `src/social_studio/` | `127.0.0.1:8000` | FastAPI web arayüzü, zamanlayıcı, çeviri ve Brand Kit |

## Ortam İzolasyonu

- **Ana Ortam (`.venv`):** `comfyui_mcp`, `social_studio`, `fastapi`, `uvicorn`, `apscheduler`, `deep-translator`, `pillow` ve `pytest` bağımlılıklarını barındırır.
- **Motor Ortamı (`ComfyUI_engine\.venv`):** PyTorch `2.11.0+cu128` uyumluluğu için `uv` ile yönetilen izole Python 3.12.16 ortamıdır.

## Veri Akışı

```text
[Tarayıcı :8000] ──► [social_studio/app.py]
                            │
    ┌───────────────────────┼───────────────────────┐
    ▼                       ▼                       ▼
[prompt_gen.py]       [scheduler.py]          [image_ops.py]
(TR→EN + Enhancer)    (APScheduler + db.py)   (Pillow Brand Kit)
    │                                               ▲
    └──────────► [comfy_launcher.py] ───────────────┘
                        │
                        ▼
              [ComfyUI Engine :8188]
                        ▲
                        │
              [comfyui_mcp/server.py] ◄── [AI Ajanları]
```

## Modül Sorumlulukları

- `src/comfyui_mcp/server.py`: `MCPServer` (`mcp` 2.x) üzerinden araçları dışa açar.
- `src/comfyui_mcp/client.py`: ComfyUI HTTP ve WebSocket API istemcisi.
- `src/comfyui_mcp/workflows.py`: ComfyUI JSON workflow şablonları.
- `src/social_studio/comfy_launcher.py`: ComfyUI'ın ayakta olup olmadığını denetler, kapalıysa otomatik başlatır.
- `src/social_studio/db.py`: `social_studio.db` SQLite şeması ve CRUD işlemleri.
- `src/social_studio/instagram.py`: Instagram paylaşım entegrasyon katmanı.
