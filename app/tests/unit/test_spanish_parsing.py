from datetime import datetime

from app.domain.rules.dates import resolve_expiry_date, resolve_relative_date
from app.domain.rules.quantities import extract_containerized_item_name, extract_quantity, infer_unit_from_item


def test_extract_quantity_understands_spanish_number_words() -> None:
    assert extract_quantity("dos huevos") == 2
    assert extract_quantity("una unidad") == 1


def test_containerized_item_name_implies_unit() -> None:
    assert extract_containerized_item_name("guarda 5 paquetes de papas para mañana") == "paquetes de papas"
    assert infer_unit_from_item("paquetes de papas") == "unidad"


def test_resolve_relative_date_understands_days_offset() -> None:
    reference = datetime(2026, 4, 6)
    assert resolve_relative_date("3 días", reference).isoformat() == "2026-04-09"


def test_resolve_relative_date_understands_months_offset() -> None:
    reference = datetime(2026, 4, 6)
    assert resolve_relative_date("en 1 mes", reference).isoformat() == "2026-05-06"
    assert resolve_relative_date("2 meses", reference).isoformat() == "2026-06-06"


def test_resolve_relative_date_understands_spanish_month_name() -> None:
    reference = datetime(2026, 4, 6)
    assert resolve_relative_date("3 de junio", reference).isoformat() == "2026-06-03"


def test_resolve_relative_date_rolls_past_day_month_into_next_year() -> None:
    reference = datetime(2026, 1, 3)
    assert resolve_relative_date("2 de enero", reference).isoformat() == "2027-01-02"
    assert resolve_relative_date("3 de enero", reference).isoformat() == "2026-01-03"
    assert resolve_relative_date("4 de enero", reference).isoformat() == "2026-01-04"


def test_resolve_expiry_date_repairs_past_iso_year_outside_window() -> None:
    reference = datetime(2026, 4, 7)
    assert resolve_expiry_date("2024-04-20", reference).isoformat() == "2026-04-20"
