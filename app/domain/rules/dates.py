import calendar
import re
import unicodedata
from datetime import date, datetime, timedelta

RELATIVE_DATE_ALIASES = {
    "hoy": 0,
    "mañana": 1,
    "manana": 1,
    "pasado mañana": 2,
    "pasado manana": 2,
}

MAX_EXPIRY_HORIZON_DAYS = 366

SPANISH_MONTHS = {
    "enero": 1,
    "febrero": 2,
    "marzo": 3,
    "abril": 4,
    "mayo": 5,
    "junio": 6,
    "julio": 7,
    "agosto": 8,
    "septiembre": 9,
    "setiembre": 9,
    "octubre": 10,
    "noviembre": 11,
    "diciembre": 12,
}


def resolve_relative_date(raw_value: str | None, reference: datetime) -> date | None:
    if not raw_value:
        return None
    normalized = raw_value.strip().lower()
    if normalized in RELATIVE_DATE_ALIASES:
        return _coerce_expiry_window((reference + timedelta(days=RELATIVE_DATE_ALIASES[normalized])).date(), reference)
    normalized_ascii = _strip_accents(normalized)

    day_offset_match = re.search(r"(?:en\s+)?(\d+)\s+dias?", normalized_ascii)
    if day_offset_match:
        return _coerce_expiry_window((reference + timedelta(days=int(day_offset_match.group(1)))).date(), reference)

    month_offset_match = re.search(r"(?:en\s+)?(\d+|un|una)\s+mes(?:es)?", normalized_ascii)
    if month_offset_match:
        months = _parse_spanish_count(month_offset_match.group(1))
        if months is not None:
            return _coerce_expiry_window(_add_months(reference.date(), months), reference)

    month_match = re.search(
        r"(\d{1,2})\s+de\s+(enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|setiembre|octubre|noviembre|diciembre)(?:\s+de\s+(\d{4}))?",
        normalized_ascii,
    )
    if month_match:
        day = int(month_match.group(1))
        month = SPANISH_MONTHS[month_match.group(2)]
        year = int(month_match.group(3)) if month_match.group(3) else reference.year
        resolved = date(year, month, day)
        return _coerce_expiry_window(resolved, reference)

    slash_match = re.search(r"(\d{1,2})/(\d{1,2})(?:/(\d{4}))?", normalized_ascii)
    if slash_match:
        day = int(slash_match.group(1))
        month = int(slash_match.group(2))
        year = int(slash_match.group(3)) if slash_match.group(3) else reference.year
        resolved = date(year, month, day)
        return _coerce_expiry_window(resolved, reference)
    return None


def resolve_expiry_date(raw_value: str | None, reference: datetime) -> date | None:
    if not raw_value:
        return None
    try:
        parsed = date.fromisoformat(raw_value)
    except ValueError:
        parsed = None

    if parsed is not None:
        return _coerce_expiry_window(parsed, reference)
    return resolve_relative_date(raw_value, reference)


def validate_date_order(
    expires_on: date | None, best_before_on: date | None, frozen_on: date | None
) -> bool:
    chosen = expires_on or best_before_on
    if chosen and frozen_on and chosen < frozen_on:
        return False
    return True


def _strip_accents(value: str) -> str:
    return "".join(
        character
        for character in unicodedata.normalize("NFD", value)
        if unicodedata.category(character) != "Mn"
    )


def _parse_spanish_count(raw_value: str) -> int | None:
    normalized = raw_value.strip().lower()
    if normalized.isdigit():
        return int(normalized)
    if normalized in {"un", "una"}:
        return 1
    return None


def _add_months(base_date: date, months: int) -> date:
    target_month_index = (base_date.month - 1) + months
    year = base_date.year + (target_month_index // 12)
    month = (target_month_index % 12) + 1
    last_day = calendar.monthrange(year, month)[1]
    day = min(base_date.day, last_day)
    return date(year, month, day)


def _coerce_expiry_window(candidate: date, reference: datetime) -> date | None:
    today = reference.date()
    upper_bound = today + timedelta(days=MAX_EXPIRY_HORIZON_DAYS)

    if today <= candidate <= upper_bound:
        return candidate

    rolled = _next_annual_occurrence(candidate.month, candidate.day, today)
    if today <= rolled <= upper_bound:
        return rolled
    return None


def _next_annual_occurrence(month: int, day: int, today: date) -> date:
    current_year = _safe_date(today.year, month, day)
    if current_year is not None and current_year >= today:
        return current_year

    next_year = _safe_date(today.year + 1, month, day)
    if next_year is not None:
        return next_year

    if current_year is not None:
        return current_year
    raise ValueError(f"Invalid month/day combination: {month}/{day}")


def _safe_date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None
