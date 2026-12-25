"""Russian copy, captions, inline keyboards and rich-message blocks."""

from __future__ import annotations

import html
from typing import Any

from .config import Config
from .formatting import (
    format_bytes,
    format_expiry,
    format_remaining,
    format_trial_summary,
    status_info,
)

CALLBACK_MENU = "menu:show"
CALLBACK_TRIAL_START = "trial:start"
CALLBACK_TRIAL_CONFIRM = "trial:confirm"
CALLBACK_SUB_SHOW = "sub:show"
CALLBACK_SUB_COPY = "sub:copy"
CALLBACK_CLIENTS = "clients:show"
CALLBACK_HELP = "help:show"

# Custom OS icons from https://gomo6.wtf/emojis/pack/random-icons
EMOJI_ANDROID = "[e:0ffa7961-ffdd-45b0-86c3-890c0ad73468]"
EMOJI_APPLE = "[e:1798d842-c46b-4120-b547-973abf62d633]"
EMOJI_WINDOWS = "[e:6a65c2af-0b40-4e49-b0d3-f34f46a51188]"

STATUS_HINTS = {
    "expired": "Срок действия истёк. Продление подписки появится в следующих обновлениях бота.",
    "quota_exceeded": "Лимит трафика исчерпан. Продление или смена тарифа появится позже.",
    "disabled": "Подписка отключена. Обратись к администратору сервиса, если это ошибка.",
    "unavailable": "Не удалось собрать ключ. Попробуй обновить подписку чуть позже.",
}


def trial_summary(cfg: Config) -> str:
    return format_trial_summary(cfg.trial_days, cfg.trial_quota_gb, cfg.trial_max_devices)


def _btn(text: str, callback_data: str) -> dict[str, str]:
    return {"text": text, "callback_data": callback_data}


def _url_btn(text: str, url: str) -> dict[str, str]:
    return {"text": text, "url": url}


def empty_keyboard() -> dict[str, Any]:
    return {"inline_keyboard": []}


def start_keyboard(cfg: Config) -> dict[str, Any]:
    return {
        "inline_keyboard": [
            [_btn("🎁 Создать пробную подписку", CALLBACK_TRIAL_START)],
            [_btn("📊 Моя подписка", CALLBACK_SUB_SHOW), _btn("📱 Клиенты", CALLBACK_CLIENTS)],
            [_btn("❓ Помощь", CALLBACK_HELP), _url_btn("🌐 О проекте", cfg.docs_page("index.html"))],
        ]
    }


def trial_warning_keyboard() -> dict[str, Any]:
    return {
        "inline_keyboard": [
            [
                _btn("✅ Да, продолжить", CALLBACK_TRIAL_CONFIRM),
                _btn("❌ Отмена", CALLBACK_MENU),
            ]
        ]
    }


def loading_keyboard() -> dict[str, Any]:
    return empty_keyboard()


def help_keyboard(cfg: Config) -> dict[str, Any]:
    return {
        "inline_keyboard": [
            [_btn("📱 Клиенты", CALLBACK_CLIENTS), _btn("🏠 В меню", CALLBACK_MENU)]
        ]
    }


def subscription_keyboard(has_subscription: bool = True) -> dict[str, Any]:
    if not has_subscription:
        return {
            "inline_keyboard": [
                [_btn("🎁 Создать пробную подписку", CALLBACK_TRIAL_START)],
                [_btn("🏠 В меню", CALLBACK_MENU)],
            ]
        }
    return {
        "inline_keyboard": [
            [_btn("🔄 Обновить", CALLBACK_SUB_SHOW), _btn("📋 Ссылка и ключ", CALLBACK_SUB_COPY)],
            [_btn("📱 Клиенты", CALLBACK_CLIENTS), _btn("🏠 В меню", CALLBACK_MENU)],
        ]
    }


def error_keyboard(action: str) -> dict[str, Any]:
    return {
        "inline_keyboard": [
            [_btn("🔄 Попробовать снова", action), _btn("🏠 В меню", CALLBACK_MENU)]
        ]
    }


# ---------------------------------------------------------------------------
# Captions
# ---------------------------------------------------------------------------


def start_caption(cfg: Config) -> str:
    return (
        "<b>Allotrope</b> — личный VPN-сервер за одну команду.\n\n"
        "🛡 Устойчивый к DPI туннель: TLS/WS под обычный HTTPS и DTLS-SRTP под WebRTC-медиа.\n"
        "🚀 Один ключ — все серверы и устройства: Android, macOS, Windows.\n"
        f"🎁 Попробуй бесплатно: <b>{html.escape(trial_summary(cfg))}</b>.\n\n"
        "Выбери действие ниже 👇"
    )


def trial_warning_caption() -> str:
    return (
        "🧪 <b>Allotrope пока в бете</b>\n\n"
        "Проект активно развивается: возможны сбои, перезапуски и нестабильная работа. "
        "Пробная подписка предоставляется <b>«как есть»</b>, без гарантий скорости и доступности.\n\n"
        "Уверен, что хочешь продолжить?"
    )


def creating_caption() -> str:
    return "⏳ <b>Создаём твою подписку…</b>\n\nОбычно это занимает несколько секунд."


def loading_subscription_caption() -> str:
    return "⏳ <b>Загружаем данные подписки…</b>"


def trial_error_caption() -> str:
    return (
        "😔 <b>Не удалось создать подписку</b>\n\n"
        "Сервер не ответил или произошла временная ошибка. Попробуй ещё раз через минуту."
    )


def subscription_error_caption() -> str:
    return (
        "😔 <b>Не удалось загрузить подписку</b>\n\n"
        "Проверь соединение и попробуй ещё раз чуть позже."
    )


def no_subscription_caption(cfg: Config) -> str:
    return (
        "📊 <b>Моя подписка</b>\n\n"
        "У тебя пока нет подписки Allotrope.\n"
        f"Можно создать бесплатную пробную: <b>{html.escape(trial_summary(cfg))}</b>."
    )


def subscription_caption(
    sub: dict[str, Any],
    *,
    title: str = "📊 <b>Моя подписка Allotrope</b>",
    note: str | None = None,
    status_hint: bool = True,
) -> str:
    status_key = str(sub.get("status") or "").lower()
    emoji, label = status_info(status_key)
    expires_at = sub.get("expires_at")
    expires_in = sub.get("expires_in_seconds")
    quota = sub.get("quota_bytes")
    used = int(sub.get("used_bytes") or 0)
    remaining = sub.get("remaining_bytes")
    max_devices = int(sub.get("max_devices") or 0)
    active_devices = int(sub.get("active_devices") or 0)

    lines = [
        title,
        "",
        f"Статус: {emoji} <b>{html.escape(label)}</b>",
    ]
    if expires_at is not None:
        lines.append(f"📅 До: <b>{html.escape(format_expiry(int(expires_at)))}</b>")
    if expires_in is not None:
        lines.append(f"⏳ Осталось: <b>{html.escape(format_remaining(int(expires_in)))}</b>")
    traffic = f"<b>{html.escape(format_bytes(used))}</b>"
    if quota is None:
        traffic += " <i>(без лимита)</i>"
    else:
        traffic += f" из <b>{html.escape(format_bytes(int(quota)))}</b>"
        if remaining is not None:
            traffic += f"\nОстаток: <b>{html.escape(format_bytes(int(remaining)))}</b>"
    lines.append(f"📊 Трафик: {traffic}")
    if max_devices:
        lines.append(f"📱 Устройства: <b>{active_devices} из {max_devices}</b>")

    if note:
        lines.append(f"\n<i>{html.escape(note)}</i>")
    if status_hint and status_key in STATUS_HINTS:
        lines.append(f"\n⚠️ {html.escape(STATUS_HINTS[status_key])}")
    return "\n".join(lines)


def trial_created_caption(sub: dict[str, Any]) -> str:
    return subscription_caption(
        sub,
        title="🎉 <b>Подписка готова!</b>",
        note="Ссылка для добавления придёт следующим сообщением.",
    )


def trial_existing_caption(sub: dict[str, Any]) -> str:
    status_key = str(sub.get("status") or "").lower()
    if status_key == "active":
        title = "🎁 <b>Пробная подписка уже активна</b>"
    else:
        title = "⌛️ <b>Пробная подписка уже использована</b>"
    return subscription_caption(
        sub,
        title=title,
        note="Пробный период доступен один раз на аккаунт Gomo6.",
    )


def help_caption(cfg: Config) -> str:
    return (
        "❓ <b>Помощь</b>\n\n"
        "<b>Команды</b>\n"
        "/start — главное меню\n"
        "/subscription — моя подписка\n"
        "/clients — скачать клиент\n"
        "/help — эта справка\n\n"
        "<b>Пробная подписка</b>\n"
        f"{html.escape(trial_summary(cfg))} — один раз на аккаунт Gomo6.\n\n"
        "Если VPN не подключается: проверь интернет, обнови подписку в приложении "
        "или заново вставь ссылку на странице клиента."
    )


# ---------------------------------------------------------------------------
# Rich messages (blocks)
# ---------------------------------------------------------------------------


def _client_buttons(cfg: Config) -> list[dict[str, Any]]:
    return [
        {
            "text": "Android",
            "url": cfg.docs_page("android.html"),
            "style": "success",
        },
        {
            "text": "macOS",
            "url": cfg.docs_page("macos.html"),
            "style": "primary",
        },
        {
            "text": "Windows",
            "url": cfg.docs_page("windows.html"),
            "style": "primary",
        },
    ]


def clients_rich_blocks(cfg: Config, sub: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    # Kept as one single template for both /clients and the post-trial message.
    del sub
    return [
        {"type": "heading", "level": 2, "text": "Установи клиент Allotrope"},
        {
            "type": "paragraph",
            "text": (
                "Выбери своё устройство — на странице клиента есть инструкция "
                "и актуальная сборка:"
            ),
        },
        {
            "type": "list",
            "ordered": False,
            "items": [
                {"text": f"{EMOJI_ANDROID} Android"},
                {"text": f"{EMOJI_APPLE} macOS"},
                {"text": f"{EMOJI_WINDOWS} Windows"},
            ],
        },
        {"type": "buttons", "align": "center", "buttons": _client_buttons(cfg)},
        {
            "type": "paragraph",
            "text": (
                "После установки вставь ссылку-подписку или ключ ATP1-… в приложении "
                "Allotrope."
            ),
        },
        {
            "type": "buttons",
            "align": "center",
            "buttons": [
                {
                    "text": "Все клиенты и сравнение",
                    "url": cfg.docs_page("clients.html"),
                    "style": "link",
                }
            ],
        },
    ]


MAX_COPY_TEXT = 512


def _copy_button(text: str, value: str) -> dict[str, Any] | None:
    if not value or len(value) > MAX_COPY_TEXT:
        return None
    return {"text": text, "copy_text": value, "style": "link"}


def _copy_link_buttons(url: str) -> list[dict[str, Any]]:
    buttons: list[dict[str, Any]] = []
    copy_button = _copy_button("📋 Скопировать ссылку", url)
    if copy_button:
        buttons.append(copy_button)
    buttons.append({"text": "🔗 Открыть", "url": url, "style": "primary"})
    return buttons


def subscription_created_rich_blocks(sub: dict[str, Any]) -> list[dict[str, Any]]:
    blocks: list[dict[str, Any]] = [
        {"type": "heading", "level": 2, "text": "Подписка создана"}
    ]
    url = str(sub.get("subscription_url") or "")
    key = str(sub.get("key") or "")
    if url:
        blocks.append(
            {
                "type": "paragraph",
                "text": f"Ссылка для добавления: [url={url}]{url}[/url]",
            }
        )
        blocks.append(
            {"type": "buttons", "align": "center", "buttons": _copy_link_buttons(url)}
        )
    elif key:
        blocks.append({"type": "paragraph", "text": "Ключ для добавления:"})
        copy_key = _copy_button("Скопировать ключ", key)
        if copy_key:
            blocks.append(
                {"type": "buttons", "align": "center", "buttons": [copy_key]}
            )
        else:
            blocks.append({"type": "code", "text": key})
    else:
        blocks.append(
            {
                "type": "paragraph",
                "text": "Ссылка для добавления появится в разделе «Моя подписка».",
            }
        )
    return blocks


def subscription_created_fallback_text(sub: dict[str, Any]) -> str:
    lines = ["<b>Подписка создана</b>", ""]
    url = str(sub.get("subscription_url") or "")
    key = str(sub.get("key") or "")
    if url:
        safe_url = html.escape(url, quote=True)
        lines.append(f"Ссылка для добавления: <a href=\"{safe_url}\">{html.escape(url)}</a>")
    elif key:
        lines.append("Ключ для добавления:")
        lines.append(html.escape(key))
    else:
        lines.append("Ссылка для добавления появится в разделе «Моя подписка».")
    return "\n".join(lines)


def subscription_created_fallback_keyboard(sub: dict[str, Any]) -> dict[str, Any]:
    url = str(sub.get("subscription_url") or "")
    if not url:
        return empty_keyboard()
    return {"inline_keyboard": [[_url_btn("Открыть ссылку", url)]]}


def copy_rich_blocks(sub: dict[str, Any]) -> list[dict[str, Any]]:
    blocks: list[dict[str, Any]] = [
        {"type": "heading", "level": 2, "text": "🔑 Ссылка и ключ"}
    ]
    url = str(sub.get("subscription_url") or "")
    key = str(sub.get("key") or "")
    if url:
        blocks.append({"type": "paragraph", "text": "Ссылка для добавления:"})
        blocks.append({"type": "paragraph", "text": f"[url={url}]{url}[/url]"})
        blocks.append(
            {"type": "buttons", "align": "center", "buttons": _copy_link_buttons(url)}
        )
    if key:
        blocks.append({"type": "paragraph", "text": "Ключ для ручного добавления:"})
        copy_key = _copy_button("🔑 Скопировать ключ", key)
        if copy_key:
            blocks.append(
                {"type": "buttons", "align": "center", "buttons": [copy_key]}
            )
        else:
            # Central keys can be ~1.7k chars (all servers bundled), longer than
            # the copy_text 512-char limit. Show the full key as a code block.
            blocks.append({"type": "code", "text": key})
    blocks.append(
        {
            "type": "paragraph",
            "text": "Это секретные данные — не пересылай их посторонним.",
        }
    )
    return blocks


def copy_fallback_text(sub: dict[str, Any]) -> str:
    lines = ["<b>Ссылка и ключ</b>", ""]
    url = str(sub.get("subscription_url") or "")
    key = str(sub.get("key") or "")
    if url:
        safe_url = html.escape(url, quote=True)
        lines.append(f"Ссылка: <a href=\"{safe_url}\">{html.escape(url)}</a>")
        lines.append("")
    if key:
        lines.append(f"Ключ: {html.escape(key)}")
        lines.append("")
    lines.append("Это секретные данные — не пересылай их посторонним.")
    return "\n".join(lines)


def copy_fallback_keyboard(sub: dict[str, Any]) -> dict[str, Any]:
    url = str(sub.get("subscription_url") or "")
    if not url:
        return empty_keyboard()
    return {"inline_keyboard": [[_url_btn("🔗 Открыть", url)]]}


def clients_fallback_text(cfg: Config) -> str:
    return (
        "<b>Установи клиент Allotrope</b>\n\n"
        "Выбери своё устройство — на странице клиента есть инструкция и актуальная сборка:\n"
        f"• <a href=\"{html.escape(cfg.docs_page('android.html'), quote=True)}\">Android</a>\n"
        f"• <a href=\"{html.escape(cfg.docs_page('macos.html'), quote=True)}\">macOS</a>\n"
        f"• <a href=\"{html.escape(cfg.docs_page('windows.html'), quote=True)}\">Windows</a>\n\n"
        "После установки вставь ссылку-подписку или ключ ATP1-… в приложении."
    )


def clients_fallback_keyboard(cfg: Config) -> dict[str, Any]:
    return {
        "inline_keyboard": [
            [
                _url_btn("Android", cfg.docs_page("android.html")),
                _url_btn("macOS", cfg.docs_page("macos.html")),
                _url_btn("Windows", cfg.docs_page("windows.html")),
            ],
            [_url_btn("Все клиенты", cfg.docs_page("clients.html"))],
        ]
    }
