import logging
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.security import validate_pan

logger = logging.getLogger("idea2proof.pan")


def verify_pan_via_provider(
    pan: str, profile_name: str, name_on_pan: str | None = None
) -> dict[str, Any]:
    local = validate_pan(pan, profile_name, name_on_pan)
    if not local["valid"]:
        return {**local, "mode": "format_only", "sandbox": True}

    settings = get_settings()
    if settings.pan_mode == "sandbox_api" and settings.pan_api_url:
        try:
            res = httpx.post(
                settings.pan_api_url,
                headers={"Authorization": f"Bearer {settings.pan_api_key}"},
                json={"pan": local["pan"], "name": name_on_pan or profile_name},
                timeout=8.0,
            )
            res.raise_for_status()
            payload = res.json()
            return {
                **local,
                "mode": "sandbox_api",
                "provider_status": payload.get("status", "verified_sandbox"),
                "sandbox": True,
            }
        except Exception as exc:
            logger.warning("PAN sandbox_api unreachable (%s); using format_only", exc)

    return {
        **local,
        "mode": "format_only",
        "provider_status": "format_valid_sandbox",
        "sandbox": True,
    }
