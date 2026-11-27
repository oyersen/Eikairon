"""Pluggable social media publishers (Instagram, Facebook, LinkedIn, YouTube)."""

from pathlib import Path
from typing import Protocol

import httpx

from social_studio.instagram import InstagramClient, InstagramError, get_ig_token
from social_studio.secrets_store import get_secret


class PublishError(Exception):
    """Raised when publishing to a social media platform fails."""


class SocialPublisher(Protocol):
    async def publish(self, image_path: Path, caption: str, image_url: str = "") -> str: ...


class InstagramPublisher:
    def __init__(self, ig_user_id: str, access_token: str) -> None:
        self.client = InstagramClient(ig_user_id, access_token)

    async def publish(self, image_path: Path, caption: str, image_url: str = "") -> str:
        if not image_url:
            raise PublishError("Instagram Graph API için public_base_url (HTTPS) gereklidir.")
        try:
            return await self.client.publish_image_url(image_url, caption)
        except InstagramError as exc:
            raise PublishError(str(exc)) from exc


class FacebookPublisher:
    BASE_URL = "https://graph.facebook.com/v21.0"

    def __init__(self, page_id: str, access_token: str) -> None:
        self.page_id = page_id.strip()
        self.access_token = access_token.strip()

    async def publish(self, image_path: Path, caption: str, image_url: str = "") -> str:
        if not self.page_id or not self.access_token:
            raise PublishError("Facebook Page ID veya Access Token tanımlı değil.")
        if not image_path.is_file():
            raise PublishError(f"Görsel bulunamadı: {image_path}")

        async with httpx.AsyncClient(timeout=30.0) as client:
            with image_path.open("rb") as fh:
                resp = await client.post(
                    f"{self.BASE_URL}/{self.page_id}/photos",
                    data={"message": caption, "access_token": self.access_token},
                    files={"source": (image_path.name, fh, "image/png")},
                )
            if resp.status_code >= 400:
                raise PublishError(f"Facebook yayını başarısız: {resp.text}")
            return str(resp.json().get("post_id") or resp.json().get("id") or "")


class LinkedInPublisher:
    BASE_URL = "https://api.linkedin.com/v2"

    def __init__(self, author_urn: str, access_token: str) -> None:
        self.author_urn = author_urn.strip()
        self.access_token = access_token.strip()

    async def publish(self, image_path: Path, caption: str, image_url: str = "") -> str:
        if not self.author_urn or not self.access_token:
            raise PublishError("LinkedIn Author URN veya Access Token tanımlı değil.")
        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "X-Restli-Protocol-Version": "2.0.0",
        }
        payload = {
            "author": self.author_urn,
            "lifecycleState": "PUBLISHED",
            "specificContent": {
                "com.linkedin.ugc.ShareContent": {
                    "shareCommentary": {"text": caption},
                    "shareMediaCategory": "NONE",
                }
            },
            "visibility": {"com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"},
        }
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(f"{self.BASE_URL}/ugcPosts", headers=headers, json=payload)
            if resp.status_code >= 400:
                raise PublishError(f"LinkedIn yayını başarısız: {resp.text}")
            return str(resp.json().get("id", "linkedin_post"))


class YouTubePublisher:
    def __init__(self, access_token: str) -> None:
        self.access_token = access_token.strip()

    async def publish(self, image_path: Path, caption: str, image_url: str = "") -> str:
        if not self.access_token:
            raise PublishError("YouTube Access Token tanımlı değil.")
        raise PublishError(
            "YouTube Data API v3 yalnızca video/Shorts yüklemesini destekler; "
            "görsel akışı hazırlanıyor."
        )


def get_publisher(platform: str, settings: dict[str, str]) -> SocialPublisher:
    """Instantiate the requested social media publisher using encrypted keyring tokens."""
    pid = (platform or "instagram").strip().lower()
    if pid == "instagram":
        uid = settings.get("ig_user_id", "")
        return InstagramPublisher(uid, get_ig_token(uid))
    if pid == "facebook":
        return FacebookPublisher(settings.get("fb_page_id", ""), get_secret("fb_access_token"))
    if pid == "linkedin":
        return LinkedInPublisher(
            settings.get("linkedin_author_urn", ""), get_secret("linkedin_access_token")
        )
    if pid == "youtube":
        return YouTubePublisher(get_secret("youtube_access_token"))
    raise PublishError(f"Desteklenmeyen platform: {platform}")
