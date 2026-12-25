"""Long-polling Telegram-style bot for Allotrope on the Gomo6 messenger."""

from __future__ import annotations

import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable

from . import __version__, texts
from .allotrope import AllotropeClient, AllotropeError
from .config import Config
from .gomo import Gomo6ApiError, Gomo6Client, extract_photo_file_id
from .payloads import build_trial_payload, external_id_for_user

log = logging.getLogger("allotrope_bot")

ROOT = Path(__file__).resolve().parents[1]
BANNER_PATH = ROOT / "assets" / "banner.png"
AVATAR_PATH = ROOT / "assets" / "avatar.png"

BOT_COMMANDS = [
    {"command": "start", "description": "Главное меню"},
    {"command": "subscription", "description": "Моя подписка"},
    {"command": "clients", "description": "Скачать клиент"},
    {"command": "help", "description": "Помощь"},
]

SHORT_DESCRIPTION = "Личный VPN Allotrope — попробуй бесплатно"
DESCRIPTION = (
    "Allotrope — личный VPN-сервер за одну команду. Устойчивый к DPI туннель, "
    "клиенты для Android, macOS и Windows. Оформи бесплатную пробную подписку "
    "прямо в чате."
)


def _command_from_text(text: str) -> str | None:
    stripped = text.strip()
    if not stripped.startswith("/"):
        return None
    token = stripped.split(maxsplit=1)[0]
    name = token[1:].split("@", 1)[0].strip().lower()
    return name or None


class BotApp:
    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self.gomo = Gomo6Client(cfg.gomo6_token, cfg.gomo6_api_base)
        self.api = AllotropeClient(
            cfg.allotrope_api_url, cfg.allotrope_api_token, cfg.allotrope_timeout
        )
        self._stop = threading.Event()
        self._executor = ThreadPoolExecutor(
            max_workers=cfg.max_workers, thread_name_prefix="allotrope-update"
        )
        self._locks_guard = threading.Lock()
        self._user_locks: dict[str, threading.Lock] = {}
        self._banner_guard = threading.Lock()
        self._banner_file_id: str | None = None
        self._banner_bytes: bytes | None = None

    # -- lifecycle ---------------------------------------------------------

    def request_stop(self) -> None:
        self._stop.set()

    def run(self) -> bool:
        log.info("starting Allotrope Gomo6 bot v%s", __version__)
        me = self._wait_for_me()
        if me is None:
            return False
        log.info(
            "authorized as @%s (%s)",
            me.get("username") or "unknown",
            me.get("id") or "unknown",
        )
        self._configure_bot()

        offset: int | None = None
        while not self._stop.is_set():
            try:
                updates = self.gomo.get_updates(
                    offset=offset,
                    timeout=self.cfg.poll_timeout,
                    limit=100,
                )
            except Gomo6ApiError as exc:
                if exc.code == 409:
                    log.warning("getUpdates rejected with 409 (webhook active); deleting webhook")
                    try:
                        self.gomo.delete_webhook(drop_pending_updates=False)
                    except Gomo6ApiError as delete_exc:
                        log.warning("deleteWebhook failed: %s", delete_exc)
                else:
                    log.warning("getUpdates failed: %s", exc)
                self._stop.wait(3)
                continue

            for update in updates:
                update_id = update.get("update_id")
                if isinstance(update_id, int):
                    offset = max(offset or 0, update_id + 1)
                if self._stop.is_set():
                    break
                self._executor.submit(self._handle_update_safe, update)

        log.info("stopping Allotrope Gomo6 bot")
        self._executor.shutdown(wait=False, cancel_futures=True)
        return True

    def _wait_for_me(self) -> dict[str, Any] | None:
        while not self._stop.is_set():
            try:
                return self.gomo.get_me()
            except Gomo6ApiError as exc:
                if exc.code in (401, 403, 404):
                    log.error(
                        "Gomo6 rejected GOMO6_BOT_TOKEN (%s). Fix the token and restart.",
                        exc,
                    )
                    return None
                log.error("cannot reach Gomo6 API yet: %s", exc)
                self._stop.wait(5)
        return None

    def _configure_bot(self) -> None:
        self._safe_setup("deleteWebhook", lambda: self.gomo.delete_webhook(False))
        self._safe_setup(
            "setMyCommands",
            lambda: self.gomo.set_my_commands(BOT_COMMANDS),
        )
        self._safe_setup(
            "setMyShortDescription",
            lambda: self.gomo.set_my_short_description(SHORT_DESCRIPTION),
        )
        self._safe_setup(
            "setMyDescription",
            lambda: self.gomo.set_my_description(DESCRIPTION),
        )
        if self.cfg.set_profile:
            try:
                avatar = AVATAR_PATH.read_bytes()
            except OSError as exc:
                log.warning("cannot read avatar asset: %s", exc)
            else:
                self._safe_setup(
                    "setMyProfilePhoto",
                    lambda: self.gomo.set_my_profile_photo(avatar),
                )

    def _safe_setup(self, label: str, action: Callable[[], Any]) -> None:
        try:
            action()
            log.info("bot setup ok: %s", label)
        except Gomo6ApiError as exc:
            log.warning("bot setup failed (%s): %s", label, exc)

    # -- update dispatch ---------------------------------------------------

    def _handle_update_safe(self, update: dict[str, Any]) -> None:
        try:
            self._handle_update(update)
        except Exception:
            log.exception("failed to handle update %s", update.get("update_id"))

    def _handle_update(self, update: dict[str, Any]) -> None:
        callback = update.get("callback_query")
        if isinstance(callback, dict):
            self._handle_callback(callback)
            return
        message = update.get("message")
        if isinstance(message, dict):
            self._handle_message(message)

    # -- commands ----------------------------------------------------------

    def _handle_message(self, message: dict[str, Any]) -> None:
        user = message.get("from")
        if not isinstance(user, dict) or user.get("is_bot"):
            return
        chat = message.get("chat") or {}
        chat_id = chat.get("id") or message.get("conversation_id")
        if not chat_id:
            return
        command = _command_from_text(str(message.get("text") or ""))
        log.info("message command=%s", command or "text")
        if command in ("subscription", "sub", "status"):
            self._send_subscription_photo(str(chat_id), user)
        elif command in ("clients", "client", "download"):
            message_id = message.get("message_id")
            self._send_clients_prompt(
                str(chat_id), reply_to_message_id=str(message_id) if message_id else None
            )
        elif command == "help":
            self._send_banner(
                str(chat_id),
                texts.help_caption(self.cfg),
                texts.help_keyboard(self.cfg),
            )
        elif command in ("trial", "try", "free"):
            self._send_banner(
                str(chat_id),
                texts.trial_warning_caption(),
                texts.trial_warning_keyboard(),
            )
        else:
            # /start and any plain text open the main menu.
            self._send_banner(
                str(chat_id),
                texts.start_caption(self.cfg),
                texts.start_keyboard(self.cfg),
            )

    # -- callbacks ---------------------------------------------------------

    def _handle_callback(self, callback: dict[str, Any]) -> None:
        callback_id = str(callback.get("id") or "")
        data = str(callback.get("data") or "")
        user = callback.get("from")
        if not isinstance(user, dict):
            user = {}
        message = callback.get("message")
        if not isinstance(message, dict):
            self._answer(callback_id, "Сообщение устарело — открой /start", show_alert=True)
            return
        chat = message.get("chat") or {}
        chat_id = chat.get("id") or message.get("conversation_id")
        message_id = message.get("message_id")
        if not chat_id or not message_id:
            self._answer(callback_id, "Сообщение устарело — открой /start", show_alert=True)
            return
        chat_id = str(chat_id)
        message_id = str(message_id)
        log.info("callback data=%s", data)

        if data == texts.CALLBACK_TRIAL_START:
            self._answer(callback_id)
            self._edit_caption(
                chat_id,
                message_id,
                texts.trial_warning_caption(),
                texts.trial_warning_keyboard(),
            )
        elif data in (texts.CALLBACK_MENU, "trial:cancel"):
            self._answer(callback_id)
            self._edit_caption(
                chat_id,
                message_id,
                texts.start_caption(self.cfg),
                texts.start_keyboard(self.cfg),
            )
        elif data == texts.CALLBACK_TRIAL_CONFIRM:
            self._answer(callback_id, "Создаём подписку…")
            self._create_trial_flow(chat_id, message_id, user)
        elif data == texts.CALLBACK_SUB_SHOW:
            self._answer(callback_id)
            self._show_subscription_in_message(chat_id, message_id, user)
        elif data == texts.CALLBACK_SUB_COPY:
            self._answer(callback_id)
            self._send_copy_info(chat_id, message_id, user)
        elif data == texts.CALLBACK_CLIENTS:
            self._answer(callback_id)
            self._send_clients_prompt(chat_id, reply_to_message_id=message_id)
        elif data == texts.CALLBACK_HELP:
            self._answer(callback_id)
            self._edit_caption(
                chat_id,
                message_id,
                texts.help_caption(self.cfg),
                texts.help_keyboard(self.cfg),
            )
        else:
            self._answer(callback_id, "Кнопка устарела — открой /start", show_alert=True)

    # -- Gomo6 helpers -----------------------------------------------------

    def _answer(
        self,
        callback_id: str,
        text: str | None = None,
        *,
        show_alert: bool = False,
    ) -> None:
        if not callback_id:
            return
        try:
            self.gomo.answer_callback_query(
                callback_id, text=text, show_alert=show_alert
            )
        except Gomo6ApiError as exc:
            log.debug("answerCallbackQuery failed: %s", exc)

    def _try_chat_action(self, chat_id: str) -> None:
        try:
            self.gomo.send_chat_action(chat_id, "typing")
        except Gomo6ApiError as exc:
            log.debug("sendChatAction failed: %s", exc)

    def _edit_caption(
        self,
        chat_id: str,
        message_id: str,
        caption: str,
        reply_markup: dict[str, Any] | None,
    ) -> None:
        try:
            self.gomo.edit_message_caption(
                chat_id,
                message_id,
                caption,
                parse_mode="HTML",
                reply_markup=reply_markup,
            )
            return
        except Gomo6ApiError as exc:
            log.warning("editMessageCaption failed: %s", exc)
            if exc.code != 400:
                return
        # If the original photo failed to send and we fell back to text, the
        # same UI still works through editMessageText.
        try:
            self.gomo.edit_message_text(
                chat_id,
                message_id,
                caption,
                parse_mode="HTML",
                reply_markup=reply_markup,
            )
        except Gomo6ApiError as exc:
            log.warning("editMessageText fallback failed: %s", exc)

    def _banner_data(self) -> bytes:
        if self._banner_bytes is None:
            self._banner_bytes = BANNER_PATH.read_bytes()
        return self._banner_bytes

    def _get_banner_file_id(self) -> str | None:
        with self._banner_guard:
            return self._banner_file_id

    def _set_banner_file_id(self, file_id: str | None) -> None:
        with self._banner_guard:
            self._banner_file_id = file_id

    def _send_banner(
        self,
        chat_id: str,
        caption: str,
        reply_markup: dict[str, Any] | None,
    ) -> None:
        cached = self._get_banner_file_id()
        if cached:
            try:
                return self.gomo.send_photo(
                    chat_id,
                    cached,
                    caption=caption,
                    parse_mode="HTML",
                    reply_markup=reply_markup,
                )
            except Gomo6ApiError as exc:
                if exc.code in (400, 404):
                    log.warning("cached banner file_id rejected: %s", exc)
                    self._set_banner_file_id(None)
                else:
                    log.warning("sendPhoto with cached banner failed: %s", exc)
                    cached = None
        try:
            if not cached:
                data = self._banner_data()
                # Gomo6 Bot API parses multipart form values as plain strings,
                # so nested JSON like reply_markup cannot be attached in the
                # same multipart request. Upload the photo first, then attach
                # the inline keyboard with a normal JSON API call.
                message = self.gomo.send_photo(
                    chat_id,
                    data,
                    caption=caption,
                    parse_mode="HTML",
                    reply_markup=None,
                )
                file_id = extract_photo_file_id(message)
                if file_id:
                    self._set_banner_file_id(file_id)
                if reply_markup is not None:
                    message_id = message.get("message_id")
                    if message_id:
                        try:
                            self.gomo.edit_message_reply_markup(
                                chat_id, str(message_id), reply_markup
                            )
                        except Gomo6ApiError as exc:
                            log.warning(
                                "editMessageReplyMarkup after banner upload failed: %s",
                                exc,
                            )
                            try:
                                self.gomo.edit_message_caption(
                                    chat_id,
                                    str(message_id),
                                    caption,
                                    parse_mode="HTML",
                                    reply_markup=reply_markup,
                                )
                            except Gomo6ApiError as fallback_exc:
                                log.warning(
                                    "editMessageCaption fallback after banner upload failed: %s",
                                    fallback_exc,
                                )
                return message
        except (Gomo6ApiError, OSError) as exc:
            log.warning("sendPhoto failed (%s); falling back to text message", exc)
        # Last-resort fallback: the same caption and keyboard as a text message.
        self.gomo.send_message(
            chat_id,
            caption,
            parse_mode="HTML",
            reply_markup=reply_markup,
        )

    def _send_rich_or_fallback(
        self,
        chat_id: str,
        blocks: list[dict[str, Any]],
        fallback_text: str,
        fallback_keyboard: dict[str, Any],
        *,
        reply_to_message_id: str | None = None,
    ) -> None:
        try:
            self.gomo.send_rich_message(
                chat_id, blocks, reply_to_message_id=reply_to_message_id
            )
            return
        except Gomo6ApiError as exc:
            log.warning("sendRichMessage failed (%s); falling back to HTML", exc)
        self.gomo.send_message(
            chat_id,
            fallback_text,
            parse_mode="HTML",
            reply_markup=fallback_keyboard,
            reply_to_message_id=reply_to_message_id,
        )

    def _send_clients_prompt(
        self,
        chat_id: str,
        *,
        reply_to_message_id: str | None = None,
    ) -> None:
        # The exact same message is used by /clients, the Clients button and
        # the follow-up after trial creation.
        self._send_rich_or_fallback(
            chat_id,
            texts.clients_rich_blocks(self.cfg),
            texts.clients_fallback_text(self.cfg),
            texts.clients_fallback_keyboard(self.cfg),
            reply_to_message_id=reply_to_message_id,
        )

    def _send_subscription_created(
        self, chat_id: str, sub: dict[str, Any]
    ) -> None:
        self._send_rich_or_fallback(
            chat_id,
            texts.subscription_created_rich_blocks(sub),
            texts.subscription_created_fallback_text(sub),
            texts.subscription_created_fallback_keyboard(sub),
        )

    # -- Allotrope flows ---------------------------------------------------

    def _user_lock(self, key: str) -> threading.Lock:
        with self._locks_guard:
            lock = self._user_locks.get(key)
            if lock is None:
                lock = threading.Lock()
                self._user_locks[key] = lock
            return lock

    def _fetch_subscription(self, user: dict[str, Any]) -> dict[str, Any] | None:
        external_id = external_id_for_user(user)
        summary = self.api.find_subscription(external_id)
        if not summary:
            return None
        subscription_id = summary.get("id")
        if subscription_id is None:
            return summary
        try:
            return self.api.get_subscription(subscription_id)
        except AllotropeError as exc:
            log.warning(
                "cannot load subscription #%s detail (%s); using list summary",
                subscription_id,
                exc,
            )
            return summary

    def _send_subscription_photo(self, chat_id: str, user: dict[str, Any]) -> None:
        self._try_chat_action(chat_id)
        try:
            sub = self._fetch_subscription(user)
        except (AllotropeError, ValueError) as exc:
            log.warning("subscription request failed: %s", exc)
            self._send_banner(
                chat_id,
                texts.subscription_error_caption(),
                texts.error_keyboard(texts.CALLBACK_SUB_SHOW),
            )
            return
        if sub:
            caption = texts.subscription_caption(sub)
            keyboard = texts.subscription_keyboard(True)
        else:
            caption = texts.no_subscription_caption(self.cfg)
            keyboard = texts.subscription_keyboard(False)
        self._send_banner(chat_id, caption, keyboard)

    def _show_subscription_in_message(
        self, chat_id: str, message_id: str, user: dict[str, Any]
    ) -> None:
        self._edit_caption(
            chat_id, message_id, texts.loading_subscription_caption(), texts.loading_keyboard()
        )
        self._try_chat_action(chat_id)
        try:
            sub = self._fetch_subscription(user)
        except (AllotropeError, ValueError) as exc:
            log.warning("subscription request failed: %s", exc)
            self._edit_caption(
                chat_id,
                message_id,
                texts.subscription_error_caption(),
                texts.error_keyboard(texts.CALLBACK_SUB_SHOW),
            )
            return
        if sub:
            caption = texts.subscription_caption(sub)
            keyboard = texts.subscription_keyboard(True)
        else:
            caption = texts.no_subscription_caption(self.cfg)
            keyboard = texts.subscription_keyboard(False)
        self._edit_caption(chat_id, message_id, caption, keyboard)

    def _send_copy_info(self, chat_id: str, message_id: str, user: dict[str, Any]) -> None:
        try:
            sub = self._fetch_subscription(user)
        except (AllotropeError, ValueError) as exc:
            log.warning("subscription lookup for copy failed: %s", exc)
            self._edit_caption(
                chat_id,
                message_id,
                texts.subscription_error_caption(),
                texts.error_keyboard(texts.CALLBACK_SUB_SHOW),
            )
            return
        if not sub:
            self._edit_caption(
                chat_id,
                message_id,
                texts.no_subscription_caption(self.cfg),
                texts.subscription_keyboard(False),
            )
            return
        self._send_rich_or_fallback(
            chat_id,
            texts.copy_rich_blocks(sub),
            texts.copy_fallback_text(sub),
            texts.copy_fallback_keyboard(sub),
            reply_to_message_id=message_id,
        )

    def _create_trial_flow(
        self, chat_id: str, message_id: str, user: dict[str, Any]
    ) -> None:
        user_id = str(user.get("id") or "").strip()
        if not user_id:
            self._edit_caption(
                chat_id,
                message_id,
                texts.trial_error_caption(),
                texts.error_keyboard(texts.CALLBACK_MENU),
            )
            return
        lock = self._user_lock(user_id)
        with lock:
            self._edit_caption(
                chat_id,
                message_id,
                texts.creating_caption(),
                texts.loading_keyboard(),
            )
            self._try_chat_action(chat_id)

            try:
                existing = self._fetch_subscription(user)
            except (AllotropeError, ValueError) as exc:
                log.warning("trial pre-check failed for user %s: %s", user_id, exc)
                self._edit_caption(
                    chat_id,
                    message_id,
                    texts.trial_error_caption(),
                    texts.error_keyboard(texts.CALLBACK_TRIAL_CONFIRM),
                )
                return
            if existing:
                self._edit_caption(
                    chat_id,
                    message_id,
                    texts.trial_existing_caption(existing),
                    texts.subscription_keyboard(True),
                )
                return

            try:
                payload = build_trial_payload(user, self.cfg)
                sub, warnings = self.api.create_subscription(payload)
            except ValueError as exc:
                log.error("cannot build trial payload for user %s: %s", user_id, exc)
                self._edit_caption(
                    chat_id,
                    message_id,
                    texts.trial_error_caption(),
                    texts.error_keyboard(texts.CALLBACK_TRIAL_CONFIRM),
                )
                return
            except AllotropeError as exc:
                if exc.status == 409:
                    try:
                        existing = self._fetch_subscription(user)
                    except (AllotropeError, ValueError):
                        existing = None
                    if existing:
                        self._edit_caption(
                            chat_id,
                            message_id,
                            texts.trial_existing_caption(existing),
                            texts.subscription_keyboard(True),
                        )
                        return
                log.warning(
                    "trial creation failed for user %s: status=%s error=%s",
                    user_id,
                    exc.status,
                    exc.message,
                )
                self._edit_caption(
                    chat_id,
                    message_id,
                    texts.trial_error_caption(),
                    texts.error_keyboard(texts.CALLBACK_TRIAL_CONFIRM),
                )
                return

            if warnings:
                log.warning(
                    "trial #%s created with %d server warning(s): %s",
                    sub.get("id"),
                    len(warnings),
                    "; ".join(warnings)[:400],
                )
            log.info(
                "trial subscription #%s created for Gomo6 user %s",
                sub.get("id"),
                user_id,
            )
            self._edit_caption(
                chat_id,
                message_id,
                texts.trial_created_caption(sub),
                texts.subscription_keyboard(True),
            )
            # Two new messages in order: (1) "Подписка создана" with the link,
            # (2) the same clients message that /clients sends.
            try:
                self._send_subscription_created(chat_id, sub)
            except Gomo6ApiError as exc:
                log.warning("subscription-created message failed: %s", exc)
            try:
                self._send_clients_prompt(chat_id)
            except Gomo6ApiError as exc:
                log.warning("clients message failed after trial creation: %s", exc)
