"""Image post-processing utilities: logo/watermark and title text overlay."""

from pathlib import Path
from typing import Literal

from PIL import Image, ImageDraw, ImageFont

LogoPosition = Literal["top-right", "top-left", "bottom-right", "bottom-left"]


def _parse_hex_color(
    color: str | tuple[int, ...],
    default: tuple[int, ...],
    alpha: int | None = None,
) -> tuple[int, ...]:
    if isinstance(color, tuple):
        return color
    cleaned = color.strip().lstrip("#")
    if len(cleaned) != 6:
        return default
    try:
        r = int(cleaned[0:2], 16)
        g = int(cleaned[2:4], 16)
        b = int(cleaned[4:6], 16)
        return (r, g, b, alpha) if alpha is not None else (r, g, b)
    except ValueError:
        return default


def _load_font(
    size: int, font_path: str | None = None
) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates: list[str] = []
    if font_path and font_path.strip():
        candidates.append(font_path.strip())
    candidates.extend(("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"))
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size=size)
    return ImageFont.load_default()


def ensure_sample_logo(logos_dir: Path) -> Path:
    """Create a default transparent Eikairon watermark PNG if logos_dir has no images."""
    logos_dir.mkdir(parents=True, exist_ok=True)
    sample_path = logos_dir / "eikairon_sample.png"
    existing = [p for p in logos_dir.iterdir() if p.suffix.lower() in {".png", ".webp", ".jpg"}]
    if existing:
        return sample_path if sample_path.exists() else existing[0]

    img = Image.new("RGBA", (320, 96), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([(4, 4), (316, 92)], radius=20, fill=(15, 23, 42, 200))
    draw.rounded_rectangle([(14, 18), (68, 78)], radius=14, fill=(99, 102, 241, 255))
    icon_font = _load_font(36)
    text_font = _load_font(34)
    draw.text((29, 26), "E", font=icon_font, fill=(255, 255, 255, 255))
    draw.text((84, 27), "Eikairon", font=text_font, fill=(248, 250, 252, 255))
    img.save(sample_path, format="PNG")
    return sample_path


def apply_brand_overlay(
    image_path: str | Path,
    title_text: str = "",
    logo_path: str | Path | None = None,
    font_path: str | None = None,
    title_color: tuple[int, int, int] | str = (248, 250, 252),
    bar_color: tuple[int, int, int, int] | str = (15, 23, 42, 185),
    logo_position: LogoPosition = "top-right",
    logo_scale: float = 0.16,
    logo_opacity: float = 0.85,
    watermark_text: str = "",
) -> Path:
    """Apply optional title banner, corner logo watermark, and subtle text watermark."""
    target = Path(image_path)
    clean_title = title_text.strip()
    clean_wm = watermark_text.strip()
    has_logo = logo_path is not None and Path(logo_path).is_file()

    if not clean_title and not has_logo and not clean_wm:
        return target

    rgb_title = _parse_hex_color(title_color, (248, 250, 252))
    rgba_title = (rgb_title[0], rgb_title[1], rgb_title[2], 255)
    rgba_bar = _parse_hex_color(bar_color, (15, 23, 42, 185), alpha=185)
    safe_scale = max(0.05, min(0.5, float(logo_scale)))
    safe_opacity = max(0.1, min(1.0, float(logo_opacity)))

    with Image.open(target).convert("RGBA") as base:
        width, height = base.size
        bar_height = max(64, int(height * 0.14)) if clean_title else 0

        if clean_title:
            overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
            draw = ImageDraw.Draw(overlay)
            draw.rectangle(
                [(0, height - bar_height), (width, height)],
                fill=rgba_bar,  # type: ignore[arg-type]
            )
            font_size = max(20, int(bar_height * 0.42))
            font = _load_font(font_size, font_path=font_path)
            bbox = draw.textbbox((0, 0), clean_title, font=font)
            text_w = bbox[2] - bbox[0]
            text_h = bbox[3] - bbox[1]
            text_x = max(16, (width - text_w) // 2)
            text_y = height - bar_height + (bar_height - text_h) // 2
            draw.text((text_x, text_y), clean_title, font=font, fill=rgba_title)
            base = Image.alpha_composite(base, overlay)

        if clean_wm:
            wm_layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
            wm_draw = ImageDraw.Draw(wm_layer)
            wm_font = _load_font(max(18, int(width * 0.028)), font_path=font_path)
            wm_bbox = wm_draw.textbbox((0, 0), clean_wm, font=wm_font)
            wm_w = wm_bbox[2] - wm_bbox[0]
            wm_h = wm_bbox[3] - wm_bbox[1]
            margin = max(16, int(width * 0.03))
            wm_x = width - wm_w - margin
            wm_y = height - wm_h - (bar_height + margin if clean_title else margin)
            wm_alpha = int(255 * safe_opacity * 0.75)
            wm_draw.text(
                (wm_x + 1, wm_y + 1), clean_wm, font=wm_font, fill=(0, 0, 0, wm_alpha // 2)
            )
            wm_draw.text((wm_x, wm_y), clean_wm, font=wm_font, fill=(255, 255, 255, wm_alpha))
            base = Image.alpha_composite(base, wm_layer)

        if has_logo and logo_path is not None:
            with Image.open(logo_path).convert("RGBA") as logo:
                max_logo_w = max(48, int(width * safe_scale))
                ratio = max_logo_w / logo.width
                new_size = (max_logo_w, max(1, int(logo.height * ratio)))
                resized_logo = logo.resize(new_size, Image.Resampling.LANCZOS)
                if safe_opacity < 1.0:
                    alpha = resized_logo.getchannel("A")
                    alpha = alpha.point(lambda p: int(p * safe_opacity))
                    resized_logo.putalpha(alpha)
                margin = max(16, int(width * 0.03))
                bottom_offset = bar_height + margin if clean_title else margin
                positions = {
                    "top-right": (width - resized_logo.width - margin, margin),
                    "top-left": (margin, margin),
                    "bottom-right": (
                        width - resized_logo.width - margin,
                        height - resized_logo.height - bottom_offset,
                    ),
                    "bottom-left": (margin, height - resized_logo.height - bottom_offset),
                }
                pos = positions.get(logo_position, positions["top-right"])
                base.alpha_composite(resized_logo, dest=pos)

        base.convert("RGB").save(target, format="PNG")
    return target
