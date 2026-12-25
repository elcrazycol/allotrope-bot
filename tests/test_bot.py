from __future__ import annotations

import unittest
from datetime import datetime, timezone

from allotrope_bot import texts
from allotrope_bot.config import Config, ConfigError
from allotrope_bot.formatting import (
    format_bytes,
    format_expiry,
    format_remaining,
    format_trial_summary,
    plural_ru,
    status_info,
)
from allotrope_bot.gomo import encode_multipart, extract_photo_file_id
from allotrope_bot.payloads import build_trial_payload, external_id_for_user, subscriber_name


def make_config(**overrides: object) -> Config:
    base = dict(
        gomo6_token="gomo6_bot_" + "0" * 64,
        allotrope_api_token="atp_test",
        trial_days=3,
        trial_quota_gb=10.0,
        trial_max_devices=2,
    )
    base.update(overrides)
    return Config(**base)  # type: ignore[arg-type]


def sample_subscription(**overrides: object) -> dict[str, object]:
    sub: dict[str, object] = {
        "id": 7,
        "status": "active",
        "expires_at": 1798322400,
        "expires_in_seconds": 2 * 86400 + 5 * 3600,
        "used_bytes": 512 * 1024 * 1024,
        "quota_bytes": 10 * 1024**3,
        "remaining_bytes": int(9.5 * 1024**3),
        "max_devices": 2,
        "active_devices": 1,
        "subscription_url": "https://status.wtfchan.lol/sub/secret-token",
        "key": "ATP1-TEST-KEY",
    }
    sub.update(overrides)
    return sub


class FormattingTests(unittest.TestCase):
    def test_plural_ru(self) -> None:
        self.assertEqual(plural_ru(1, "день", "дня", "дней"), "день")
        self.assertEqual(plural_ru(3, "день", "дня", "дней"), "дня")
        self.assertEqual(plural_ru(5, "день", "дня", "дней"), "дней")
        self.assertEqual(plural_ru(11, "день", "дня", "дней"), "дней")
        self.assertEqual(plural_ru(21, "день", "дня", "дней"), "день")
        self.assertEqual(plural_ru(24, "устройство", "устройства", "устройств"), "устройства")
        self.assertEqual(plural_ru(25, "устройство", "устройства", "устройств"), "устройств")

    def test_trial_summary(self) -> None:
        self.assertEqual(
            format_trial_summary(3, 10, 2), "3 дня · 10 ГБ · 2 устройства"
        )
        self.assertEqual(
            format_trial_summary(7, 0, 5), "7 дней · без лимита · 5 устройств"
        )
        self.assertEqual(
            format_trial_summary(1, 1.5, 1), "1 день · 1,5 ГБ · 1 устройство"
        )

    def test_format_bytes(self) -> None:
        self.assertEqual(format_bytes(None), "без лимита")
        self.assertEqual(format_bytes(0), "0 Б")
        self.assertEqual(format_bytes(512), "512 Б")
        self.assertEqual(format_bytes(1024), "1 КБ")
        self.assertEqual(format_bytes(int(1.5 * 1024**3)), "1,5 ГБ")
        self.assertEqual(format_bytes(10 * 1024**3), "10 ГБ")
        self.assertEqual(format_bytes(150 * 1024**2), "150 МБ")

    def test_format_remaining(self) -> None:
        self.assertEqual(format_remaining(None), "без срока")
        self.assertEqual(format_remaining(-10), "истекла")
        self.assertEqual(format_remaining(30), "меньше минуты")
        self.assertEqual(format_remaining(12 * 60), "12 мин")
        self.assertEqual(format_remaining(5 * 3600 + 20 * 60), "5 ч 20 мин")
        self.assertEqual(format_remaining(2 * 86400 + 5 * 3600), "2 д 5 ч")

    def test_format_expiry_msk(self) -> None:
        ts = int(datetime(2026, 12, 28, 20, 59, tzinfo=timezone.utc).timestamp())
        self.assertEqual(format_expiry(ts), "28 декабря 2026, 23:59 (МСК)")
        self.assertEqual(format_expiry(None), "без срока")

    def test_status_info(self) -> None:
        self.assertEqual(status_info("active"), ("🟢", "Активна"))
        self.assertEqual(status_info("expired")[1], "Срок истёк")
        self.assertEqual(status_info("quota_exceeded")[1], "Трафик исчерпан")
        self.assertEqual(status_info("weird")[1], "weird")


class ConfigTests(unittest.TestCase):
    def test_from_env_defaults(self) -> None:
        cfg = Config.from_env(
            {
                "GOMO6_BOT_TOKEN": "gomo6_bot_" + "1" * 64,
                "ALLOTROPE_API_TOKEN": "atp_x",
            }
        )
        self.assertEqual(cfg.trial_days, 3)
        self.assertEqual(cfg.trial_quota_gb, 10.0)
        self.assertEqual(cfg.trial_max_devices, 2)
        self.assertEqual(cfg.allotrope_api_url, "http://127.0.0.1:8088/api/v1")
        self.assertEqual(cfg.trial_quota_bytes, 10 * 1024**3)

    def test_overrides_and_unlimited_quota(self) -> None:
        cfg = Config.from_env(
            {
                "GOMO6_BOT_TOKEN": "gomo6_bot_" + "1" * 64,
                "ALLOTROPE_API_TOKEN": "atp_x",
                "TRIAL_DAYS": "7",
                "TRIAL_QUOTA_GB": "0",
                "TRIAL_MAX_DEVICES": "4",
                "BOT_SET_PROFILE": "false",
            }
        )
        self.assertEqual(cfg.trial_days, 7)
        self.assertIsNone(cfg.trial_quota_bytes)
        self.assertEqual(cfg.trial_max_devices, 4)
        self.assertFalse(cfg.set_profile)

    def test_invalid_values(self) -> None:
        with self.assertRaises(ConfigError):
            Config.from_env({})
        with self.assertRaises(ConfigError):
            Config.from_env(
                {
                    "GOMO6_BOT_TOKEN": "wrong",
                    "ALLOTROPE_API_TOKEN": "atp_x",
                }
            )
        with self.assertRaises(ConfigError):
            Config.from_env(
                {
                    "GOMO6_BOT_TOKEN": "gomo6_bot_" + "1" * 64,
                    "ALLOTROPE_API_TOKEN": "atp_x",
                    "TRIAL_DAYS": "0",
                }
            )


class PayloadTests(unittest.TestCase):
    def test_external_id(self) -> None:
        self.assertEqual(external_id_for_user({"id": "u-1"}), "gomo6:u-1")
        with self.assertRaises(ValueError):
            external_id_for_user({})

    def test_subscriber_name_truncates(self) -> None:
        name = subscriber_name({"first_name": "Очень длинное имя " * 10})
        self.assertLessEqual(len(name), 64)
        self.assertTrue(name.startswith("Allotrope · "))
        self.assertEqual(
            subscriber_name({"username": "alice"}), "Allotrope · @alice"
        )
        self.assertEqual(subscriber_name({}), "Allotrope · Gomo6")

    def test_trial_payload(self) -> None:
        cfg = make_config()
        user = {
            "id": "user-uuid",
            "username": "alice",
            "first_name": "Alice",
            "last_name": "Smith",
        }
        payload = build_trial_payload(user, cfg)
        self.assertEqual(payload["external_id"], "gomo6:user-uuid")
        self.assertEqual(payload["name"], "Allotrope · Alice")
        self.assertEqual(payload["duration_days"], 3)
        self.assertEqual(payload["quota_bytes"], 10 * 1024**3)
        self.assertEqual(payload["max_devices"], 2)
        self.assertEqual(payload["metadata"]["source"], "gomo6-bot")
        self.assertEqual(payload["metadata"]["gomo6_user_id"], "user-uuid")
        self.assertEqual(payload["metadata"]["gomo6_username"], "alice")
        self.assertTrue(payload["metadata"]["trial"])

    def test_trial_payload_unlimited(self) -> None:
        payload = build_trial_payload({"id": "u"}, make_config(trial_quota_gb=0))
        self.assertIsNone(payload["quota_bytes"])


class TextTests(unittest.TestCase):
    def test_start_caption_and_keyboard(self) -> None:
        cfg = make_config()
        caption = texts.start_caption(cfg)
        self.assertIn("Allotrope", caption)
        self.assertIn("3 дня · 10 ГБ · 2 устройства", caption)
        keyboard = texts.start_keyboard(cfg)
        callbacks = [
            b.get("callback_data", b.get("url"))
            for row in keyboard["inline_keyboard"]
            for b in row
        ]
        self.assertIn(texts.CALLBACK_TRIAL_START, callbacks)
        self.assertIn(cfg.docs_page("index.html"), callbacks)

    def test_trial_warning_keyboard(self) -> None:
        kb = texts.trial_warning_keyboard()["inline_keyboard"]
        self.assertEqual(len(kb), 1)
        self.assertEqual(
            [b["callback_data"] for b in kb[0]],
            [texts.CALLBACK_TRIAL_CONFIRM, texts.CALLBACK_MENU],
        )

    def test_subscription_caption(self) -> None:
        caption = texts.subscription_caption(sample_subscription())
        self.assertIn("Активна", caption)
        self.assertIn("512 МБ", caption)
        self.assertIn("10 ГБ", caption)
        self.assertIn("1 из 2", caption)
        self.assertIn("Осталось", caption)
        self.assertIn("Открыть ссылку-подписку", caption)
        self.assertIn("https://status.wtfchan.lol/sub/secret-token", caption)

    def test_subscription_caption_expired_hint_and_escaping(self) -> None:
        caption = texts.subscription_caption(
            sample_subscription(
                status="expired",
                subscription_url=None,
                key="ATP1-<bad>",
            ),
            note="<script>alert(1)</script>",
        )
        self.assertIn("Срок действия истёк", caption)
        self.assertNotIn("<script>", caption)
        self.assertIn("&lt;script&gt;", caption)
        self.assertIn("ATP1-&lt;bad&gt;", caption)

    def test_no_subscription(self) -> None:
        caption = texts.no_subscription_caption(make_config())
        self.assertIn("пока нет подписки", caption)
        kb = texts.subscription_keyboard(False)["inline_keyboard"]
        self.assertEqual(kb[0][0]["callback_data"], texts.CALLBACK_TRIAL_START)

    def test_clients_rich_blocks(self) -> None:
        cfg = make_config()
        sub = sample_subscription()
        blocks = texts.clients_rich_blocks(cfg, sub)
        buttons = [
            b
            for block in blocks
            if block.get("type") == "buttons"
            for b in block.get("buttons", [])
        ]
        actions = [
            b.get("url") or b.get("copy_text") or b.get("callback_data")
            for b in buttons
        ]
        self.assertIn(cfg.docs_page("android.html"), actions)
        self.assertIn(cfg.docs_page("macos.html"), actions)
        self.assertIn(cfg.docs_page("windows.html"), actions)
        self.assertIn(sub["subscription_url"], actions)
        self.assertIn(sub["key"], actions)
        for button in buttons:
            action_count = sum(
                1
                for field in ("url", "callback_data", "copy_text", "switch_inline_query")
                if button.get(field)
            )
            self.assertEqual(action_count, 1, button)

    def test_clients_rich_blocks_without_sub(self) -> None:
        blocks = texts.clients_rich_blocks(make_config(), None)
        buttons = [
            b
            for block in blocks
            if block.get("type") == "buttons"
            for b in block.get("buttons", [])
        ]
        self.assertTrue(all("url" in b for b in buttons))

    def test_help_caption(self) -> None:
        caption = texts.help_caption(make_config())
        self.assertIn("/subscription", caption)
        self.assertIn("/clients", caption)
        self.assertIn("3 дня · 10 ГБ · 2 устройства", caption)


class GomoEncodingTests(unittest.TestCase):
    def test_extract_photo_file_id(self) -> None:
        self.assertEqual(
            extract_photo_file_id({"photo": [{"file_id": "f1"}, {"file_id": "f2"}]}),
            "f1",
        )
        self.assertIsNone(extract_photo_file_id({}))
        self.assertIsNone(extract_photo_file_id(None))

    def test_multipart_encoding(self) -> None:
        body, content_type = encode_multipart(
            {
                "chat_id": "chat-1",
                "caption": "<b>Привет</b>",
                "reply_markup": {"inline_keyboard": [[{"text": "Да", "callback_data": "x"}]]},
                "parse_mode": "HTML",
                "skip": None,
            },
            {"photo": ("banner.png", b"PNGDATA", "image/png")},
        )
        self.assertTrue(content_type.startswith("multipart/form-data; boundary="))
        self.assertIn(b'name="chat_id"\r\n\r\nchat-1', body)
        self.assertIn('name="reply_markup"'.encode(), body)
        self.assertIn(b'{"inline_keyboard":[[{"text":"\xd0\x94\xd0\xb0","callback_data":"x"}]]}', body)
        self.assertIn(b'name="photo"; filename="banner.png"', body)
        self.assertIn(b"Content-Type: image/png", body)
        self.assertIn(b"PNGDATA", body)
        self.assertNotIn(b'name="skip"', body)


if __name__ == "__main__":
    unittest.main()
