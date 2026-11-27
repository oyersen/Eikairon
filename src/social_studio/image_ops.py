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


def apply_brand_overlay(
    image_path: str | Path,
    title_text: str = "",
    logo_path: str | Path | None = None,
    font_path: str | None = None,
    title_color: tuple[int, int, int] | str = (248, 250, 252),
    bar_color: tuple[int, int, int, int] | str = (15, 23, 42, 185),
    logo_position: LogoPosition = "top-right",
    logo_scale: float = 0.16,
) -> Path:
    """Apply optional title banner and configurable corner logo watermark onto a generated image."""
    target = Path(image_path)
    clean_title = title_text.strip()
    has_logo = logo_path is not None and Path(logo_path).is_file()

    if not clean_title and not has_logo:
        return target

    rgb_title = _parse_hex_color(title_color, (248, 250, 252))
    rgba_title = (rgb_title[0], rgb_title[1], rgb_title[2], 255)
    rgba_bar = _parse_hex_color(bar_color, (15, 23, 42, 185), alpha=185)
    safe_scale = max(0.05, min(0.5, float(logo_scale)))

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

        if has_logo and logo_path is not None:
            with Image.open(logo_path).convert("RGBA") as logo:
                max_logo_w = max(48, int(width * safe_scale))
                ratio = max_logo_w / logo.width
                new_size = (max_logo_w, max(1, int(logo.height * ratio)))
                resized_logo = logo.resize(new_size, Image.Resampling.LANCZOS)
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
