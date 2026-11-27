"""Photography-aware prompt and Instagram caption generator with TR->EN translation."""

import logging

from deep_translator import GoogleTranslator, MyMemoryTranslator

logger = logging.getLogger(__name__)

SHOT_TYPES = {
    "auto": "",
    "product": "commercial product photography, studio hero shot",
    "portrait": "editorial portrait photography, expressive subject",
    "street": "candid street photography, urban atmosphere",
    "landscape": "breathtaking landscape photography, wide vista",
    "food": "gourmet food photography, appetizing plating, top-down or 45-degree angle",
    "architecture": "architectural photography, clean geometric lines",
}

LENSES = {
    "auto": "",
    "85mm": "shot on 85mm f/1.4 lens, creamy bokeh, shallow depth of field",
    "50mm": "shot on 50mm f/1.8 lens, natural perspective",
    "35mm": "shot on 35mm lens, environmental storytelling",
    "macro": "macro lens, extreme close-up, razor sharp micro details",
    "wide": "shot on 16mm wide-angle lens, dramatic perspective",
}

LIGHTINGS = {
    "auto": "cinematic lighting",
    "golden_hour": "warm golden hour sunlight, soft long shadows",
    "studio": "professional studio softbox lighting, clean highlights",
    "window": "soft natural window light, gentle contrast",
    "neon": "vibrant neon rim lighting, moody night atmosphere",
    "dramatic": "dramatic chiaroscuro lighting, deep shadows",
}

FILM_STYLES = {
    "auto": "ultra detailed, 8k, sharp focus",
    "kodak_portra": "Kodak Portra 400 film aesthetic, warm skin tones, subtle grain",
    "fuji_velvia": "Fujifilm Velvia 50 aesthetic, rich saturated colors",
    "bw_leica": "Leica monochrome black and white photography, high contrast",
    "teal_orange": "cinematic teal and orange color grading",
    "minimal_pastel": "minimalist pastel color palette, airy clean tones",
}


def translate_to_english(text: str) -> str:
    """Translate input text to English using Google with MyMemory fallback."""
    cleaned = text.strip()
    if not cleaned:
        return ""
    try:
        translated = GoogleTranslator(source="auto", target="en").translate(cleaned)
        if translated:
            return str(translated)
    except Exception as exc:
        logger.warning("Google translation failed, trying fallback: %s", exc)
    try:
        fallback = MyMemoryTranslator(source="tr-TR", target="en-GB").translate(cleaned)
        if fallback:
            return str(fallback)
    except Exception as exc:
        logger.warning("Fallback translation failed, using original text: %s", exc)
    return cleaned


def _format_caption(raw_subject: str, platform: str, lang: str) -> str:
    tag_base = "".join(ch for ch in raw_subject.title() if ch.isalnum()) or "Creative"
    en_subject = translate_to_english(raw_subject) if lang == "en" else raw_subject
    en_tag = "".join(ch for ch in en_subject.title() if ch.isalnum()) or "Creative"

    if platform == "linkedin":
        if lang == "en":
            return (
                f"{en_subject.capitalize()} — behind the visual craft and creative direction.\n\n"
                f"What details stand out most in this composition?\n\n"
                f"#{en_tag} #VisualDesign #CreativeDirection"
            )
        return (
            f"{raw_subject.capitalize()} — görsel tasarım ve yaratıcı süreç detayları.\n\n"
            f"Bu kompozisyonda en çok hangi detay dikkatinizi çekti?\n\n"
            f"#{tag_base} #GorselTasarim #YaraticiSurec"
        )

    if lang == "en":
        return (
            f"{en_subject.capitalize()} — take a closer look at the details ✨\n\n"
            f"Save this post and share your thoughts below!\n\n"
            f"#{en_tag} #AIArt #Photography #VisualStorytelling #DailyInspiration"
        )

    return (
        f"{raw_subject.capitalize()} — detaylara yakından bak ✨\n\n"
        f"Kaydetmeyi ve fikrini yorumda paylaşmayı unutma!\n\n"
        f"#{tag_base} #AIArt #Photography #VisualStorytelling #DailyInspiration"
    )


def build_prompt_and_caption(
    topic: str = "",
    subject: str = "",
    setting: str = "",
    details: str = "",
    shot_type: str = "auto",
    lens: str = "auto",
    lighting: str = "auto",
    film_style: str = "auto",
    custom_prompt: str = "",
    platform: str = "instagram",
    lang: str = "tr",
) -> tuple[str, str]:
    """Generate an English photography prompt and a platform/language-aware caption."""
    raw_subject = (subject or topic).strip() or "modern creative studio"

    if custom_prompt.strip():
        image_prompt = custom_prompt.strip()
    else:
        en_subject = translate_to_english(raw_subject)
        en_setting = translate_to_english(setting)
        en_details = translate_to_english(details)

        parts = [
            f"masterpiece, high-end photography of {en_subject}",
            f"set in {en_setting}" if en_setting else "",
            en_details,
            SHOT_TYPES.get(shot_type, ""),
            LENSES.get(lens, ""),
            LIGHTINGS.get(lighting, LIGHTINGS["auto"]),
            FILM_STYLES.get(film_style, FILM_STYLES["auto"]),
            "rich textures, natural color depth, balanced composition",
        ]
        image_prompt = ", ".join(p for p in parts if p)

    caption = _format_caption(raw_subject, platform=platform, lang=lang)
    return image_prompt, caption
