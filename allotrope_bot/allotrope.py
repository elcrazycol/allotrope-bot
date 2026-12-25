"""Minimal Allotrope Panel API v1 client (stdlib only)."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any


class AllotropeError(Exception):
    """Error returned by the Allotrope Panel API."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


class AllotropeClient:
    def __init__(self, base_url: str, token: str, timeout: float = 45.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout

    def _request(self, method: str, path: str, body: dict[str, Any] | None = None) -> Any:
        data: bytes | None = None
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/json",
            "User-Agent": "AllotropeGomo6Bot/1.0",
        }
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(
            self.base_url + path, data=data, headers=headers, method=method
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw = response.read()
        except urllib.error.HTTPError as exc:
            raw_error = exc.read()
            message = f"HTTP {exc.code}"
            try:
                payload = json.loads(raw_error.decode("utf-8", errors="replace"))
                error = payload.get("error")
                if isinstance(error, str) and error:
                    message = error
            except (ValueError, AttributeError):
                pass
            raise AllotropeError(exc.code, message) from None
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            reason = getattr(exc, "reason", exc)
            raise AllotropeError(0, f"Allotrope API is unavailable: {reason}") from None
        try:
            payload = json.loads(raw.decode("utf-8"))
        except ValueError:
            raise AllotropeError(0, "Allotrope API returned invalid JSON") from None
        if not payload.get("ok"):
            raise AllotropeError(
                0, str(payload.get("error") or "Allotrope API returned an error")
            )
        return payload

    def find_subscription(self, external_id: str) -> dict[str, Any] | None:
        query = urllib.parse.urlencode({"external_id": external_id, "limit": 5})
        payload = self._request("GET", f"/subscriptions?{query}")
        items = payload.get("subscriptions") or []
        if not items:
            return None
        item = items[0]
        if isinstance(item, dict):
            return item
        return None

    def get_subscription(self, subscription_id: Any) -> dict[str, Any]:
        quoted = urllib.parse.quote(str(subscription_id), safe="")
        payload = self._request("GET", f"/subscriptions/{quoted}")
        subscription = payload.get("subscription")
        if not isinstance(subscription, dict):
            raise AllotropeError(0, "Allotrope API returned no subscription")
        return subscription

    def create_subscription(self, body: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
        payload = self._request("POST", "/subscriptions", body)
        subscription = payload.get("subscription")
        if not isinstance(subscription, dict):
            raise AllotropeError(0, "Allotrope API returned no subscription")
        warnings = payload.get("warnings") or []
        if not isinstance(warnings, list):
            warnings = []
        return subscription, [str(item) for item in warnings]
