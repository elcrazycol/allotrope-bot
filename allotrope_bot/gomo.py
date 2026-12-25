"""Gomo6 Bot API v1 client (stdlib only)."""

from __future__ import annotations

import json
import mimetypes
import time
import urllib.error
import urllib.request
import uuid
from typing import Any


class Gomo6ApiError(Exception):
    """Error returned by the Gomo6 Bot API or a transport failure."""

    def __init__(
        self,
        code: int,
        description: str,
        retry_after: int | None = None,
    ) -> None:
        super().__init__(f"{code}: {description}")
        self.code = code
        self.description = description
        self.retry_after = retry_after


def _serialize_field(value: Any) -> str:
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def encode_multipart(
    fields: dict[str, Any], files: dict[str, tuple[str, bytes, str]]
) -> tuple[bytes, str]:
    boundary = "----allotrope-bot-" + uuid.uuid4().hex
    chunks: list[bytes] = []
    for key, value in fields.items():
        if value is None:
            continue
        chunks.append(f"--{boundary}\r\n".encode("utf-8"))
        chunks.append(
            f'Content-Disposition: form-data; name="{key}"\r\n\r\n'.encode("utf-8")
        )
        chunks.append(_serialize_field(value).encode("utf-8"))
        chunks.append(b"\r\n")
    for key, (filename, data, content_type) in files.items():
        content_type = content_type or mimetypes.guess_type(filename)[0] or "application/octet-stream"
        chunks.append(f"--{boundary}\r\n".encode("utf-8"))
        chunks.append(
            (
                f'Content-Disposition: form-data; name="{key}"; '
                f'filename="{filename}"\r\n'
                f"Content-Type: {content_type}\r\n\r\n"
            ).encode("utf-8")
        )
        chunks.append(data)
        chunks.append(b"\r\n")
    chunks.append(f"--{boundary}--\r\n".encode("utf-8"))
    return b"".join(chunks), f"multipart/form-data; boundary={boundary}"


def extract_photo_file_id(message: dict[str, Any] | None) -> str | None:
    if not isinstance(message, dict):
        return None
    photos = message.get("photo")
    if isinstance(photos, list):
        for item in photos:
            if isinstance(item, dict) and item.get("file_id"):
                return str(item["file_id"])
    attachments = message.get("attachments")
    if isinstance(attachments, list):
        for item in attachments:
            if isinstance(item, dict) and item.get("file_id") and item.get("type") == "photo":
                return str(item["file_id"])
    return None


class Gomo6Client:
    def __init__(
        self,
        token: str,
        base_url: str = "https://gomo6.wtf",
        request_timeout: float = 40.0,
    ) -> None:
        self.token = token
        self.base_url = base_url.rstrip("/")
        self.request_timeout = request_timeout

    def _request(
        self,
        method: str,
        params: dict[str, Any] | None = None,
        *,
        files: dict[str, tuple[str, bytes, str]] | None = None,
        timeout: float | None = None,
        retries: int = 2,
    ) -> Any:
        params = params or {}
        url = f"{self.base_url}/api/v1/bot/{method}"
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/json",
            "User-Agent": "AllotropeGomo6Bot/1.0",
        }
        if files:
            body, content_type = encode_multipart(params, files)
            headers["Content-Type"] = content_type
        else:
            body = json.dumps(params, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"

        attempt = 0
        while True:
            request = urllib.request.Request(url, data=body, headers=headers, method="POST")
            status = 0
            raw = b""
            http_error: urllib.error.HTTPError | None = None
            try:
                with urllib.request.urlopen(
                    request, timeout=timeout or self.request_timeout
                ) as response:
                    status = response.status
                    raw = response.read()
            except urllib.error.HTTPError as exc:
                http_error = exc
                status = exc.code
                try:
                    raw = exc.read()
                except Exception:
                    raw = b""
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                reason = getattr(exc, "reason", exc)
                raise Gomo6ApiError(0, f"Gomo6 API is unavailable: {reason}") from None

            payload: dict[str, Any] = {}
            if raw:
                try:
                    parsed = json.loads(raw.decode("utf-8", errors="replace"))
                    if isinstance(parsed, dict):
                        payload = parsed
                except ValueError:
                    payload = {}

            description = (
                str(payload.get("description"))
                if payload.get("description")
                else (f"HTTP {status}" if http_error else "Invalid Bot API response")
            )
            code = int(payload.get("error_code") or status or 0)
            parameters = payload.get("parameters") or {}
            retry_after_raw = (
                parameters.get("retry_after") if isinstance(parameters, dict) else None
            )
            retry_after: int | None = None
            if isinstance(retry_after_raw, (int, float)):
                retry_after = max(1, int(retry_after_raw))

            if status == 429 or code == 429:
                if attempt < retries:
                    time.sleep(retry_after or 1)
                    attempt += 1
                    continue
                raise Gomo6ApiError(429, description, retry_after)
            if http_error or status >= 400 or not payload.get("ok"):
                raise Gomo6ApiError(code or status or 500, description, retry_after)
            return payload.get("result")

    # -- info / lifecycle --------------------------------------------------

    def get_me(self) -> dict[str, Any]:
        return self._request("getMe")

    def get_updates(
        self, offset: int | None = None, timeout: int = 25, limit: int = 100
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"limit": limit, "timeout": timeout}
        if offset is not None:
            params["offset"] = offset
        result = self._request(
            "getUpdates",
            params,
            timeout=timeout + 15,
            retries=0,
        )
        return result if isinstance(result, list) else []

    def delete_webhook(self, drop_pending_updates: bool = False) -> Any:
        return self._request(
            "deleteWebhook", {"drop_pending_updates": drop_pending_updates}
        )

    def set_my_commands(self, commands: list[dict[str, Any]]) -> Any:
        return self._request("setMyCommands", {"commands": commands})

    def set_my_description(self, description: str) -> Any:
        return self._request("setMyDescription", {"description": description})

    def set_my_short_description(self, short_description: str) -> Any:
        return self._request(
            "setMyShortDescription", {"short_description": short_description}
        )

    def set_my_profile_photo(self, photo: bytes, filename: str = "avatar.png") -> Any:
        return self._request(
            "setMyProfilePhoto",
            {},
            files={"photo": (filename, photo, "image/png")},
        )

    # -- sending -----------------------------------------------------------

    def send_message(
        self,
        chat_id: str,
        text: str,
        *,
        parse_mode: str | None = None,
        reply_markup: dict[str, Any] | None = None,
        reply_to_message_id: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"chat_id": chat_id, "text": text}
        if parse_mode:
            params["parse_mode"] = parse_mode
        if reply_markup is not None:
            params["reply_markup"] = reply_markup
        if reply_to_message_id:
            params["reply_to_message_id"] = reply_to_message_id
        return self._request("sendMessage", params)

    def send_photo(
        self,
        chat_id: str,
        photo: str | bytes,
        *,
        caption: str | None = None,
        parse_mode: str | None = "HTML",
        reply_markup: dict[str, Any] | None = None,
        reply_to_message_id: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"chat_id": chat_id}
        if caption is not None:
            params["caption"] = caption
        if parse_mode:
            params["parse_mode"] = parse_mode
        if reply_markup is not None:
            params["reply_markup"] = reply_markup
        if reply_to_message_id:
            params["reply_to_message_id"] = reply_to_message_id
        if isinstance(photo, (bytes, bytearray)):
            return self._request(
                "sendPhoto",
                params,
                files={"photo": ("allotrope.png", bytes(photo), "image/png")},
            )
        params["photo"] = photo
        return self._request("sendPhoto", params)

    def send_rich_message(
        self,
        chat_id: str,
        blocks: list[dict[str, Any]],
        *,
        reply_to_message_id: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {
            "chat_id": chat_id,
            "rich_message": {"blocks": blocks},
        }
        if reply_to_message_id:
            params["reply_to_message_id"] = reply_to_message_id
        return self._request("sendRichMessage", params)

    def send_chat_action(self, chat_id: str, action: str = "typing") -> Any:
        return self._request("sendChatAction", {"chat_id": chat_id, "action": action})

    # -- editing / callbacks ----------------------------------------------

    def edit_message_caption(
        self,
        chat_id: str,
        message_id: str,
        caption: str,
        *,
        parse_mode: str | None = "HTML",
        reply_markup: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {
            "chat_id": chat_id,
            "message_id": message_id,
            "caption": caption,
        }
        if parse_mode:
            params["parse_mode"] = parse_mode
        if reply_markup is not None:
            params["reply_markup"] = reply_markup
        return self._request("editMessageCaption", params)

    def edit_message_reply_markup(
        self,
        chat_id: str,
        message_id: str,
        reply_markup: dict[str, Any] | None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {
            "chat_id": chat_id,
            "message_id": message_id,
        }
        if reply_markup is not None:
            params["reply_markup"] = reply_markup
        return self._request("editMessageReplyMarkup", params)

    def edit_message_text(
        self,
        chat_id: str,
        message_id: str,
        text: str,
        *,
        parse_mode: str | None = "HTML",
        reply_markup: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": text,
        }
        if parse_mode:
            params["parse_mode"] = parse_mode
        if reply_markup is not None:
            params["reply_markup"] = reply_markup
        return self._request("editMessageText", params)

    def answer_callback_query(
        self,
        callback_query_id: str,
        *,
        text: str | None = None,
        show_alert: bool = False,
    ) -> Any:
        params: dict[str, Any] = {"callback_query_id": callback_query_id}
        if text:
            params["text"] = text
        if show_alert:
            params["show_alert"] = True
        return self._request("answerCallbackQuery", params)
