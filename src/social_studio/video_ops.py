"""Video post-processing: TTS voiceover synthesis and FFmpeg MP4 composition."""

import subprocess
from pathlib import Path

import edge_tts
import imageio_ffmpeg
from PIL import Image, ImageSequence

VOICE_MAP = {
    "tr": "tr-TR-AhmetNeural",
    "en": "en-US-AndrewNeural",
}


async def synthesize_speech(
    text: str,
    output_path: Path,
    lang: str = "tr",
    voice: str | None = None,
) -> Path:
    """Generate a local MP3 voiceover using edge-tts."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    selected_voice = voice or VOICE_MAP.get(lang, VOICE_MAP["tr"])
    communicate = edge_tts.Communicate(text.strip(), selected_voice)
    await communicate.save(str(output_path))
    return output_path


def _extract_webp_frames(webp_path: Path, frames_dir: Path) -> int:
    frames_dir.mkdir(parents=True, exist_ok=True)
    count = 0
    with Image.open(webp_path) as img:
        for idx, frame in enumerate(ImageSequence.Iterator(img)):
            frame.convert("RGB").save(frames_dir / f"frame_{idx:04d}.png", format="PNG")
            count += 1
    return count


def compose_video_mp4(
    source_path: Path,
    output_mp4: Path,
    audio_path: Path | None = None,
    logo_path: Path | None = None,
    fps: int = 24,
) -> Path:
    """Compose animated WebP or video + optional TTS audio + optional logo into an MP4."""
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    output_mp4.parent.mkdir(parents=True, exist_ok=True)

    cmd: list[str] = [ffmpeg_exe, "-y"]
    temp_frames_dir: Path | None = None

    if source_path.suffix.lower() == ".webp":
        temp_frames_dir = output_mp4.parent / f"_frames_{output_mp4.stem}"
        _extract_webp_frames(source_path, temp_frames_dir)
        cmd.extend(["-framerate", str(fps), "-i", str(temp_frames_dir / "frame_%04d.png")])
    else:
        cmd.extend(["-i", str(source_path)])

    if audio_path and audio_path.is_file():
        cmd.extend(["-i", str(audio_path)])

    has_logo = logo_path is not None and logo_path.is_file()
    if has_logo and logo_path is not None:
        cmd.extend(["-i", str(logo_path)])
        logo_idx = 2 if (audio_path and audio_path.is_file()) else 1
        cmd.extend(["-filter_complex", f"[0:v][{logo_idx}:v]overlay=W-w-20:20"])

    cmd.extend(["-c:v", "libx264", "-pix_fmt", "yuv420p"])
    if audio_path and audio_path.is_file():
        cmd.extend(["-c:a", "aac", "-shortest"])

    cmd.append(str(output_mp4))
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    if temp_frames_dir and temp_frames_dir.exists():
        for f in temp_frames_dir.iterdir():
            f.unlink(missing_ok=True)
        temp_frames_dir.rmdir()

    return output_mp4
