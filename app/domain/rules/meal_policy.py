from collections.abc import Iterable


def prioritize_lots_for_recommendation(items: Iterable[dict]) -> list[dict]:
    return sorted(
        items,
        key=lambda item: (
            item.get("expires_on") is None,
            item.get("expires_on") or item.get("created_at"),
        ),
    )
