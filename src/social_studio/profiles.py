"""GPU VRAM and model quality profiles for flexible hardware support."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ModelProfile:
    id: str
    label: str
    checkpoint: str
    steps: int
    cfg: float
    sampler_name: str
    scheduler: str
    min_vram_gb: int


PROFILES: dict[str, ModelProfile] = {
    "fast_turbo": ModelProfile(
        id="fast_turbo",
        label="Hızlı Taslak (SDXL Turbo - ~6 sn)",
        checkpoint="sd_xl_turbo_1.0_fp16.safetensors",
        steps=6,
        cfg=1.5,
        sampler_name="euler_ancestral",
        scheduler="normal",
        min_vram_gb=6,
    ),
    "studio_sdxl": ModelProfile(
        id="studio_sdxl",
        label="Stüdyo Kalitesi (SDXL 1.0 Base - 25 Adım)",
        checkpoint="sd_xl_base_1.0.safetensors",
        steps=25,
        cfg=7.0,
        sampler_name="dpmpp_2m",
        scheduler="karras",
        min_vram_gb=8,
    ),
    "realvisxl": ModelProfile(
        id="realvisxl",
        label="Fotorealizm (RealVisXL V5.0 - 30 Adım)",
        checkpoint="RealVisXL_V5.0_fp16.safetensors",
        steps=30,
        cfg=6.0,
        sampler_name="dpmpp_2m",
        scheduler="karras",
        min_vram_gb=8,
    ),
    "juggernaut_xl": ModelProfile(
        id="juggernaut_xl",
        label="Sinematik / Reklam (Juggernaut XL v9 - 35 Adım)",
        checkpoint="Juggernaut-XL_v9_RunDiffusionPhoto_v2.safetensors",
        steps=35,
        cfg=7.0,
        sampler_name="dpmpp_2m",
        scheduler="karras",
        min_vram_gb=8,
    ),
}


def get_profile(profile_id: str) -> ModelProfile:
    """Return requested profile or fall back to fast_turbo."""
    return PROFILES.get(profile_id, PROFILES["fast_turbo"])
