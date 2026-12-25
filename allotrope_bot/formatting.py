"""Human-friendly Russian formatting helpers."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

MSK = timezone(timedelta(hours=3))

MONTHS_GENITIVE = (
    "января",
    "февраля",
    "марта",
    "апреля",
    "мая",
    "июня",
    "июля",
    "августа",
    "сентября",
    "октября",
    "ноября",
    "декабря",
)


def plural_ru(number: int, one: str, few: str, many: str) -> str:
    """Pick the correct Russian plural form for a non-negative integer."""
    n = abs(int(number))
    mod100 = n % 100
    mod10 = n % 10
    if 11 <= mod100 <= 14:
        return many
    if mod10 == 1:
        return one
    if 2 <= mod10 <= 4:
        return few
    return many


def format_number(value: float, decimals: int = 1) -> str:
    """Format a number with a comma decimal separator and no trailing zeros."""
    text = f"{value:.{decimals}f}".rstrip("0").rstrip(".")
    return text.replace(".", ",") or "0"


def format_quota_gb(gb: float) -> str:
    if gb <= 0:
        return "без лимита"
    return f"{format_number(gb)} ГБ"


def format_trial_summary(days: int, quota_gb: float, max_devices: int) -> str:
    day_word = plural_ru(days, "день", "дня", "дней")
    device_word = plural_ru(max_devices, "устройство", "устройства", "устройств")
    return f"{days} {day_word} · {format_quota_gb(quota_gb)} · {max_devices} {device_word}"


def format_bytes(value: int | float | None) -> str:
    if value is None:
        return "без лимита"
    amount = float(max(0, value))
    units = ("Б", "КБ", "МБ", "ГБ", "ТБ")
    unit_index = 0
    while amount >= 1024 and unit_index < len(units) - 1:
        amount /= 1024
        unit_index += 1
    if unit_index == 0:
        return f"{int(round(amount))} Б"
    if amount >= 100:
        return f"{int(round(amount))} {units[unit_index]}"
    return f"{format_number(amount, 1)} {units[unit_index]}"


def format_remaining(seconds: int | None) -> str:
    if seconds is None:
        return "без срока"
    if seconds <= 0:
        return "истекла"
    days, rem = divmod(int(seconds), 86400)
    hours, rem = divmod(rem, 3600)
    minutes = rem // 60
    if days > 0:
        return f"{days} д {hours} ч"
    if hours > 0:
        return f"{hours} ч {minutes} мин"
    if minutes > 0:
        return f"{minutes} мин"
    return "меньше минуты"


def format_expiry(timestamp: int | None) -> str:
    if timestamp is None:
        return "без срока"
    try:
        dt = datetime.fromtimestamp(int(timestamp), tz=MSK)
    except (OverflowError, OSError, ValueError):
        return "неизвестно"
    return f"{dt.day} {MONTHS_GENITIVE[dt.month - 1]} {dt.year}, {dt:%H:%M} (МСК)"


def status_info(status: str | None) -> tuple[str, str]:
    """Return (emoji, Russian label) for an Allotrope subscription status."""
    key = (status or "").strip().lower()
    mapping = {
        "active": ("🟢", "Активна"),
        "expired": ("🔴", "Срок истёк"),
        "quota_exceeded": ("🟠", "Трафик исчерпан"),
        "disabled": ("⚪️", "Отключена"),
        "unavailable": ("🟡", "Недоступна"),
    }
    if key in mapping:
        return mapping[key]
    return ("⚪️", key or "Неизвестно")
