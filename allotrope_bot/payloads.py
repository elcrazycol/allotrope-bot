"""Pure helpers that build Allotrope API payloads from Gomo6 users."""

from __future__ import annotations

from typing import Any

from .config import Config

EXTERNAL_ID_PREFIX = "gomo6:"


def external_id_for_user(user: dict[str, Any]) -> str:
    user_id = str(user.get("id") or "").strip()
    if not user_id:
        raise ValueError("Gomo6 user id is missing")
    return f"{EXTERNAL_ID_PREFIX}{user_id}"


def subscriber_name(user: dict[str, Any]) -> str:
    first_name = str(user.get("first_name") or "").strip()
    username = str(user.get("username") or "").strip()
    if first_name:
        name = f"Allotrope · {first_name}"
    elif username:
        name = f"Allotrope · @{username}"
    else:
        name = "Allotrope · Gomo6"
    if len(name) > 64:
        name = name[:63].rstrip() + "…"
    return name


def build_trial_payload(user: dict[str, Any], cfg: Config) -> dict[str, Any]:
    external_id = external_id_for_user(user)
    user_id = str(user.get("id") or "").strip()
    metadata: dict[str, Any] = {
        "source": "gomo6-bot",
        "gomo6_user_id": user_id,
        "trial": True,
    }
    username = str(user.get("username") or "").strip()
    first_name = str(user.get("first_name") or "").strip()
    last_name = str(user.get("last_name") or "").strip()
    if username:
        metadata["gomo6_username"] = username
    if first_name:
        metadata["gomo6_first_name"] = first_name[:128]
    if last_name:
        metadata["gomo6_last_name"] = last_name[:128]

    payload: dict[str, Any] = {
        "name": subscriber_name(user),
        "external_id": external_id,
        "duration_days": cfg.trial_days,
        "max_devices": cfg.trial_max_devices,
        "metadata": metadata,
    }
    quota_bytes = cfg.trial_quota_bytes
    if quota_bytes is not None:
        payload["quota_bytes"] = quota_bytes
    else:
        payload["quota_bytes"] = None
    return payload
