import re
import unicodedata
from collections.abc import Mapping

UNIT_ALIASES: Mapping[str, str] = {
    "kg": "kg",
    "kilo": "kg",
    "kilos": "kg",
    "g": "g",
    "gramos": "g",
    "l": "l",
    "litro": "l",
    "litros": "l",
    "unidad": "unidad",
    "unidades": "unidad",
}

VALID_UNITS: frozenset[str] = frozenset(UNIT_ALIASES.values())

DISCRETE_ITEM_KEYWORDS: tuple[str, ...] = (
    "huevo",
    "huevos",
)

CONTAINER_UNIT_KEYWORDS: tuple[str, ...] = (
    "paquete",
    "paquetes",
    "bolsa",
    "bolsas",
    "costal",
    "costales",
    "saco",
    "sacos",
    "caja",
    "cajas",
    "bandeja",
    "bandejas",
    "lata",
    "latas",
    "frasco",
    "frascos",
    "envase",
    "envases",
)

SPANISH_NUMBER_WORDS: Mapping[str, float] = {
    "un": 1,
    "uno": 1,
    "una": 1,
    "dos": 2,
    "tres": 3,
    "cuatro": 4,
    "cinco": 5,
    "seis": 6,
    "siete": 7,
    "ocho": 8,
    "nueve": 9,
    "diez": 10,
    "once": 11,
    "doce": 12,
}


def normalize_unit(raw_unit: str | None) -> str | None:
    if not raw_unit:
        return None
    return UNIT_ALIASES.get(raw_unit.strip().lower())


def validate_unit(unit: str | None) -> bool:
    return unit in VALID_UNITS


def validate_quantity(quantity: float | None) -> bool:
    return quantity is not None and quantity > 0


def extract_quantity(raw_text: str | None) -> float | None:
    if not raw_text:
        return None
    digit_match = re.search(r"(\d+(?:[.,]\d+)?)", raw_text)
    if digit_match:
        return float(digit_match.group(1).replace(",", "."))

    normalized = _strip_accents(raw_text.lower())
    tokens = re.findall(r"[a-z]+", normalized)
    for token in tokens:
        if token in SPANISH_NUMBER_WORDS:
            return SPANISH_NUMBER_WORDS[token]
    return None


def infer_unit_from_item(item_name: str | None) -> str | None:
    if not item_name:
        return None
    normalized = _strip_accents(item_name.lower())
    if any(keyword in normalized for keyword in DISCRETE_ITEM_KEYWORDS):
        return "unidad"
    if has_explicit_container(item_name):
        return "unidad"
    return None


def has_explicit_container(text: str | None) -> bool:
    return extract_containerized_item_name(text) is not None


def extract_containerized_item_name(text: str | None) -> str | None:
    if not text:
        return None
    match = re.search(
        r"\b(?P<container>"
        + "|".join(CONTAINER_UNIT_KEYWORDS)
        + r")\s+de\s+(?P<item>[a-záéíóúñ0-9][a-záéíóúñ0-9 ]{0,80}?)"
        r"(?=(?:\s+que\b|\s+con\b|\s+y\b|\s+para\b|\s+en\b|\s+vence\b|\s+vencen\b|\s+caduca\b|[.,;]|$))",
        text.strip().lower(),
    )
    if not match:
        return None
    item_name = f"{match.group('container')} de {match.group('item')}".strip()
    return re.sub(r"\s+", " ", item_name)


def _strip_accents(value: str) -> str:
    return "".join(
        character
        for character in unicodedata.normalize("NFD", value)
        if unicodedata.category(character) != "Mn"
    )
