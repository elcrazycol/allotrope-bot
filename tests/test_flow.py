from __future__ import annotations

import json
import threading
import unittest
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from allotrope_bot import texts
from allotrope_bot.app import BotApp
from allotrope_bot.config import Config


class FakeState:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.gomo_requests: list[dict[str, Any]] = []
        self.api_requests: list[dict[str, Any]] = []
        self.subscriptions: dict[str, dict[str, Any]] = {}
        self.created_count = 0


def make_handler(state: FakeState, kind: str):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            pass

        def _read(self) -> bytes:
            length = int(self.headers.get("Content-Length") or 0)
            return self.rfile.read(length) if length else b""

        def _json(self, status: int, payload: dict[str, Any]) -> None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:  # noqa: N802
            if kind != "allotrope":
                self._json(404, {"ok": False, "error": "not found"})
                return
            parsed = urllib.parse.urlparse(self.path)
            body = self._read()
            with state.lock:
                state.api_requests.append(
                    {"method": "GET", "path": parsed.path, "query": urllib.parse.parse_qs(parsed.query), "auth": self.headers.get("Authorization")}
                )
                if parsed.path == "/api/v1/subscriptions":
                    ext = urllib.parse.parse_qs(parsed.query).get("external_id", [""])[0]
                    sub = state.subscriptions.get(ext)
                    subs = []
                    if sub:
                        subs.append({k: v for k, v in sub.items() if k not in ("servers", "devices")})
                    self._json(200, {"ok": True, "subscriptions": subs, "total": len(subs)})
                    return
                if parsed.path.startswith("/api/v1/subscriptions/"):
                    sub_id = parsed.path.rsplit("/", 1)[-1]
                    for sub in state.subscriptions.values():
                        if str(sub["id"]) == sub_id:
                            self._json(200, {"ok": True, "subscription": sub})
                            return
                    self._json(404, {"ok": False, "error": "not found"})
                    return
            self._json(404, {"ok": False, "error": "not found"})

        def do_POST(self) -> None:  # noqa: N802
            body = self._read()
            if kind == "gomo":
                method = self.path.rsplit("/", 1)[-1]
                content_type = self.headers.get("Content-Type") or ""
                record: dict[str, Any] = {
                    "method": method,
                    "content_type": content_type,
                    "raw": body,
                    "auth": self.headers.get("Authorization"),
                }
                if "application/json" in content_type:
                    record["json"] = json.loads(body.decode("utf-8"))
                with state.lock:
                    state.gomo_requests.append(record)
                if method == "sendPhoto":
                    chat_id = "chat-1"
                    if "json" in record:
                        chat_id = record["json"].get("chat_id", "chat-1")
                    else:
                        import re
                        match = re.search(rb'name="chat_id"\r\n\r\n([^\r]+)', body)
                        if match:
                            chat_id = match.group(1).decode()
                    self._json(200, {"ok": True, "result": {"message_id": "m-photo", "chat": {"id": chat_id}, "photo": [{"file_id": "banner-file"}]}})
                    return
                if method == "sendRichMessage":
                    payload = record.get("json", {})
                    for bi, block in enumerate(payload.get("rich_message", {}).get("blocks", [])):
                        for btn_i, button in enumerate(block.get("buttons", [])):
                            if len(str(button.get("copy_text") or "")) > 512:
                                self._json(400, {"ok": False, "error_code": 400, "description": f"block {bi} button {btn_i}: copy_text must be at most 512 characters"})
                                return
                    self._json(200, {"ok": True, "result": {"message_id": "m-rich", "chat": {"id": record.get("json", {}).get("chat_id")}}})
                    return
                if method in ("sendMessage", "editMessageText"):
                    text_value = str(record.get("json", {}).get("text") or record.get("json", {}).get("caption") or "")
                    if "<code>" in text_value:
                        self._json(400, {"ok": False, "error_code": 400, "description": "unsupported HTML tag <code>"})
                        return
                    self._json(200, {"ok": True, "result": {"message_id": "m1", "chat": {"id": "chat-1"}}})
                    return
                if method == "editMessageCaption":
                    text_value = str(record.get("json", {}).get("caption") or "")
                    if "<code>" in text_value:
                        self._json(400, {"ok": False, "error_code": 400, "description": "unsupported HTML tag <code>"})
                        return
                    self._json(200, {"ok": True, "result": {"message_id": "m1", "chat": {"id": "chat-1"}}})
                    return
                self._json(200, {"ok": True, "result": True})
                return

            # Allotrope fake
            with state.lock:
                state.api_requests.append(
                    {"method": "POST", "path": self.path, "body": json.loads(body.decode("utf-8")), "auth": self.headers.get("Authorization")}
                )
                if self.headers.get("Authorization") != "Bearer atp_test":
                    self._json(401, {"ok": False, "error": "bad token"})
                    return
                if self.path == "/api/v1/subscriptions":
                    payload = json.loads(body.decode("utf-8"))
                    state.created_count += 1
                    ext = payload["external_id"]
                    quota = payload.get("quota_bytes")
                    sub = {
                        "id": state.created_count,
                        "name": payload["name"],
                        "external_id": ext,
                        "status": "active",
                        "enabled": True,
                        "expires_at": 1798322400,
                        "expires_in_seconds": payload["duration_days"] * 86400,
                        "used_bytes": 0,
                        "quota_bytes": quota,
                        "remaining_bytes": quota,
                        "max_devices": payload["max_devices"],
                        "active_devices": 0,
                        "metadata": payload.get("metadata", {}),
                        "subscription_url": "https://status.wtfchan.lol/sub/tok123",
                        "key": "ATP1-TESTKEY",
                        "servers": [{"name": "Finland"}],
                        "devices": [],
                    }
                    state.subscriptions[ext] = sub
                    self._json(
                        201,
                        {
                            "ok": True,
                            "subscription": sub,
                            "warnings": ["Poland AI: connect timeout"],
                        },
                    )
                    return
            self._json(404, {"ok": False, "error": "not found"})

    return Handler


class FlowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.state = FakeState()
        self.servers: list[ThreadingHTTPServer] = []
        self.gomo_server, self.gomo_base = self._serve("gomo")
        self.api_server, self.api_base = self._serve("allotrope")
        self.cfg = Config(
            gomo6_token="gomo6_bot_" + "0" * 64,
            allotrope_api_token="atp_test",
            allotrope_api_url=self.api_base + "/api/v1",
            gomo6_api_base=self.gomo_base,
            trial_days=3,
            trial_quota_gb=10,
            trial_max_devices=2,
            set_profile=False,
        )
        self.app = BotApp(self.cfg)
        self.addCleanup(self.app._executor.shutdown, wait=True)
        self.addCleanup(self._close_servers)

    def _serve(self, kind: str) -> tuple[ThreadingHTTPServer, str]:
        server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.state, kind))
        self.servers.append(server)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        host, port = server.server_address
        return server, f"http://{host}:{port}"

    def _close_servers(self) -> None:
        for server in self.servers:
            server.shutdown()
            server.server_close()

    def _message(self, text: str) -> dict[str, Any]:
        return {
            "update_id": 1,
            "message": {
                "message_id": "m0",
                "conversation_id": "chat-1",
                "date": 1798115200,
                "chat": {"id": "chat-1", "type": "private", "user": {"id": "user-1", "username": "alice", "first_name": "Alice"}},
                "from": {"id": "user-1", "is_bot": False, "username": "alice", "first_name": "Alice"},
                "text": text,
                "type": "text",
            },
        }

    def _callback(self, data: str, message_id: str = "m-photo") -> dict[str, Any]:
        return {
            "update_id": 2,
            "callback_query": {
                "id": "cb-1",
                "from": {"id": "user-1", "is_bot": False, "username": "alice", "first_name": "Alice"},
                "chat_instance": "chat-1",
                "data": data,
                "message": {"message_id": message_id, "chat": {"id": "chat-1", "type": "private"}},
            },
        }

    def _gomo_calls(self, method: str) -> list[dict[str, Any]]:
        return [r for r in self.state.gomo_requests if r["method"] == method]

    def test_start_trial_flow_and_duplicate_guard(self) -> None:
        self.app._handle_update(self._message("/start"))
        photos = self._gomo_calls("sendPhoto")
        self.assertEqual(len(photos), 1)
        self.assertIn("multipart/form-data", photos[0]["content_type"])
        self.assertIn("Allotrope", photos[0]["raw"].decode("utf-8", errors="ignore"))
        # Multipart upload carries no nested JSON; keyboard is attached next.
        self.assertNotIn(b'name="reply_markup"', photos[0]["raw"])
        keyboards = self._gomo_calls("editMessageReplyMarkup")
        self.assertEqual(len(keyboards), 1)
        self.assertEqual(
            keyboards[0]["json"]["reply_markup"]["inline_keyboard"][0][0]["callback_data"],
            "trial:start",
        )

        # Cached file_id is reused for the next screen, now with JSON markup.
        self.app._handle_update(self._message("/help"))
        photos = self._gomo_calls("sendPhoto")
        self.assertEqual(len(photos), 2)
        self.assertEqual(photos[1]["json"]["photo"], "banner-file")
        self.assertIn("Помощь", photos[1]["json"]["caption"])
        self.assertIn("inline_keyboard", photos[1]["json"]["reply_markup"])

        self.app._handle_update(self._callback("trial:start"))
        edit = self._gomo_calls("editMessageCaption")[-1]["json"]
        self.assertIn("пока в бете", edit["caption"])
        self.assertEqual(edit["reply_markup"]["inline_keyboard"][0][0]["callback_data"], "trial:confirm")

        self.app._handle_update(self._callback("trial:confirm"))
        self.assertEqual(self.state.created_count, 1)
        self.assertEqual(self.state.api_requests[-1]["auth"], "Bearer atp_test")
        create_req = next(r for r in self.state.api_requests if r["method"] == "POST")
        self.assertEqual(create_req["body"]["external_id"], "gomo6:user-1")
        self.assertEqual(create_req["body"]["duration_days"], 3)
        self.assertEqual(create_req["body"]["quota_bytes"], 10 * 1024**3)
        self.assertEqual(create_req["body"]["max_devices"], 2)
        self.assertEqual(create_req["body"]["metadata"]["source"], "gomo6-bot")

        edits = self._gomo_calls("editMessageCaption")
        final_edit = edits[-1]["json"]
        self.assertIn("Подписка готова", final_edit["caption"])
        self.assertNotIn("https://status.wtfchan.lol/sub/tok123", final_edit["caption"])
        self.assertNotIn("Открыть ссылку-подписку", final_edit["caption"])

        rich = self._gomo_calls("sendRichMessage")
        self.assertEqual(len(rich), 2)
        # First new message: "Подписка создана" with the link.
        created_blocks = rich[0]["json"]["rich_message"]["blocks"]
        self.assertEqual(created_blocks[0]["text"], "Подписка создана")
        created_text = " ".join(b.get("text", "") for b in created_blocks)
        self.assertIn("Ссылка для добавления:", created_text)
        self.assertIn("https://status.wtfchan.lol/sub/tok123", created_text)
        created_actions = [
            b.get("copy_text") or b.get("url")
            for block in created_blocks
            if block.get("type") == "buttons"
            for b in block["buttons"]
        ]
        self.assertIn("https://status.wtfchan.lol/sub/tok123", created_actions)
        self.assertNotIn("ATP1-TESTKEY", created_actions)

        # Second new message: exactly the same clients message as /clients.
        clients_blocks = rich[1]["json"]["rich_message"]["blocks"]
        self.assertEqual(
            clients_blocks,
            json.loads(json.dumps(texts.clients_rich_blocks(self.cfg))),
        )
        self.assertEqual(clients_blocks[0]["text"], "Установи клиент Allotrope")
        list_items = [i["text"] for b in clients_blocks if b.get("type") == "list" for i in b["items"]]
        self.assertIn(f"{texts.EMOJI_ANDROID} Android", list_items)
        self.assertIn(f"{texts.EMOJI_APPLE} macOS", list_items)
        self.assertIn(f"{texts.EMOJI_WINDOWS} Windows", list_items)

        # Second trial attempt must not create another subscription or resend messages.
        rich_count = len(rich)
        self.app._handle_update(self._callback("trial:confirm"))
        self.assertEqual(self.state.created_count, 1)
        self.assertEqual(len(self._gomo_calls("sendRichMessage")), rich_count)
        last_edit = self._gomo_calls("editMessageCaption")[-1]["json"]
        self.assertIn("уже активна", last_edit["caption"])

    def test_subscription_and_copy_screens(self) -> None:
        self.app._handle_update(self._callback("trial:confirm"))
        self.assertEqual(self.state.created_count, 1)

        self.app._handle_update(self._callback("sub:show"))
        edit = self._gomo_calls("editMessageCaption")[-1]["json"]
        self.assertIn("Моя подписка Allotrope", edit["caption"])
        self.assertIn("Трафик", edit["caption"])
        self.assertIn("Устройства", edit["caption"])
        self.assertNotIn("https://status.wtfchan.lol/sub/tok123", edit["caption"])
        self.assertNotIn("Открыть ссылку-подписку", edit["caption"])

        before = len(self._gomo_calls("sendRichMessage"))
        self.app._handle_update(self._callback("sub:copy"))
        rich = self._gomo_calls("sendRichMessage")
        self.assertEqual(len(rich), before + 1)
        actions = [
            b.get("copy_text")
            for block in rich[-1]["json"]["rich_message"]["blocks"]
            if block.get("type") == "buttons"
            for b in block["buttons"]
            if b.get("copy_text")
        ]
        self.assertIn("https://status.wtfchan.lol/sub/tok123", actions)
        self.assertIn("ATP1-TESTKEY", actions)

    def test_copy_message_with_long_central_key(self) -> None:
        long_key = "ATP1-" + "K" * 1660
        self.state.subscriptions["gomo6:user-1"] = {
            "id": 1,
            "name": "Allotrope · Alice",
            "external_id": "gomo6:user-1",
            "status": "active",
            "expires_at": 1798322400,
            "expires_in_seconds": 86400,
            "used_bytes": 0,
            "quota_bytes": 10 * 1024**3,
            "remaining_bytes": 10 * 1024**3,
            "max_devices": 2,
            "active_devices": 0,
            "subscription_url": "https://status.wtfchan.lol/sub/tok123",
            "key": long_key,
        }
        self.app._handle_update(self._callback("sub:copy"))
        rich = self._gomo_calls("sendRichMessage")
        self.assertEqual(len(rich), 1)
        blocks = rich[0]["json"]["rich_message"]["blocks"]
        code_blocks = [b for b in blocks if b.get("type") == "code"]
        self.assertEqual(len(code_blocks), 1)
        self.assertEqual(code_blocks[0]["text"], long_key)
        for block in blocks:
            for button in block.get("buttons", []):
                if button.get("copy_text"):
                    self.assertEqual(button["copy_text"], "https://status.wtfchan.lol/sub/tok123")

    def test_subscription_without_trial(self) -> None:
        self.app._handle_update(self._message("/subscription"))
        photos = self._gomo_calls("sendPhoto")
        self.assertEqual(len(photos), 1)
        self.assertIn("пока нет подписки", photos[0]["raw"].decode("utf-8", errors="ignore"))
        keyboards = self._gomo_calls("editMessageReplyMarkup")
        self.assertEqual(
            keyboards[-1]["json"]["reply_markup"]["inline_keyboard"][0][0]["callback_data"],
            "trial:start",
        )

    def test_cancel_returns_to_menu(self) -> None:
        self.app._handle_update(self._callback("trial:start"))
        self.app._handle_update(self._callback("menu:show"))
        edit = self._gomo_calls("editMessageCaption")[-1]["json"]
        self.assertIn("личный VPN-сервер", edit["caption"])
        self.assertIn("trial:start", json.dumps(edit["reply_markup"]))


if __name__ == "__main__":
    unittest.main()
