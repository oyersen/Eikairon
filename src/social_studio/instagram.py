"""Instagram Graph API client and encrypted keyring token storage."""

import httpx
import keyring
from keyring.errors import PasswordDeleteError

TOKEN_SERVICE = "social_studio_ig"


def set_ig_token(ig_user_id: str, token: str) -> None:
    """Store Instagram access token securely in the OS credential vault."""
    uid = ig_user_id.strip()
    if uid and token.strip():
        keyring.set_password(TOKEN_SERVICE, uid, token.strip())


def get_ig_token(ig_user_id: str) -> str:
    """Retrieve Instagram access token from the OS credential vault."""
    uid = ig_user_id.strip()
    if not uid:
        return ""
    return keyring.get_password(TOKEN_SERVICE, uid) or ""


def delete_ig_token(ig_user_id: str) -> None:
    """Remove Instagram access token from the OS credential vault."""
    uid = ig_user_id.strip()
    if not uid:
        return
    try:
        keyring.delete_password(TOKEN_SERVICE, uid)
    except PasswordDeleteError:
        pass


def has_ig_token(ig_user_id: str) -> bool:
    """Return True if a token exists in keyring for the given user ID."""
    return bool(get_ig_token(ig_user_id))


class InstagramError(Exception):
    """Raised when Instagram Graph API returns an error."""


class InstagramClient:
    """Minimal async client for Instagram Graph API."""

    BASE_URL = "https://graph.facebook.com/v21.0"

    def __init__(self, ig_user_id: str, access_token: str) -> None:
        self.ig_user_id = ig_user_id.strip()
        self.access_token = access_token.strip()

    async def publish_image_url(self, image_url: str, caption: str) -> str:
        """Create a media container and publish it to Instagram."""
        if not self.ig_user_id or not self.access_token:
            raise InstagramError("Instagram credentials are not configured.")

        async with httpx.AsyncClient(timeout=30.0) as client:
            create_resp = await client.post(
                f"{self.BASE_URL}/{self.ig_user_id}/media",
                data={
                    "image_url": image_url,
                    "caption": caption,
                    "access_token": self.access_token,
                },
            )
            if create_resp.status_code >= 400:
                raise InstagramError(f"Container creation failed: {create_resp.text}")
            creation_id = create_resp.json().get("id")
            if not creation_id:
                raise InstagramError(f"Missing creation_id in response: {create_resp.text}")

            publish_resp = await client.post(
                f"{self.BASE_URL}/{self.ig_user_id}/media_publish",
                data={
                    "creation_id": creation_id,
                    "access_token": self.access_token,
                },
            )
            if publish_resp.status_code >= 400:
                raise InstagramError(f"Publish failed: {publish_resp.text}")
            media_id = publish_resp.json().get("id")
            if not media_id:
                raise InstagramError(f"Missing media id in response: {publish_resp.text}")
            return str(media_id)
