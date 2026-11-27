# Eikairon — Görsel Sanat ve Tasarım Rehberi

> **Doğru anda görünen kare.**

Bu doküman, Eikairon görsel sanat editörleri ve tasarımcılar için prompt yapısını, kalite profillerini ve Brand Kit katmanını açıklar.

## 1. GPU ve Kalite Profilleri (`src/social_studio/profiles.py`)

Donanım kapasitesine ve kullanım amacına göre iki profil tanımlıdır:

| Profil | Model | Adım (Steps) | Sampler / Scheduler | CFG | Kullanım Amacı |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `fast_turbo` | `sd_xl_turbo_1.0_fp16.safetensors` | Düşük | Turbo uyumlu | Düşük | Hızlı taslak ve kompozisyon testi |
| `studio_sdxl` | `sd_xl_base_1.0.safetensors` | 25 | `dpmpp_2m` / `karras` | 7.0 | Yüksek detay, stüdyo kalitesi |

## 2. Yapılandırılmış Prompt ve Çeviri (`src/social_studio/prompt_gen.py`)

Modelin (SDXL) İngilizce anlama kapasitesinden tam verim almak için girdi üç yapısal alana bölünür:
- **Subject (Konu):** Ana özne ve eylem.
- **Setting (Ortam):** Mekân, atmosfer ve arka plan.
- **Details (Detaylar):** Işık, lens, renk paleti ve doku.

Türkçe girilen alanlar `deep-translator` ile otomatik olarak İngilizceye çevrilir, fotoğrafçılık preset'leriyle zenginleştirilir ve üretim öncesinde kullanıcıya şeffaf önizleme olarak sunulur.

## 3. Brand Kit Bindirme (`src/social_studio/image_ops.py`)

Üretilen ham görseller `apply_brand_overlay` fonksiyonu ile Pillow üzerinden işlenir:
- Marka logosu ve filigran konumlandırma
- Tipografik başlık bindirme
- Çıktılar `outputs/` dizinine kaydedilir
