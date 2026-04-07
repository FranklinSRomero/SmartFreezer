from app.core.config import get_settings
from app.main import create_app


def test_create_app_disables_dev_routes_when_flag_is_false(monkeypatch) -> None:
    monkeypatch.setenv("ENABLE_DEV_ROUTES", "false")
    get_settings.cache_clear()

    app = create_app()
    paths = {route.path for route in app.routes}

    assert "/health" in paths
    assert "/webhooks/telegram" in paths
    assert "/drafts" not in paths
    assert "/inventory/lots" not in paths
    assert "/reminders" not in paths
    assert "/recommendations/preview" not in paths

    get_settings.cache_clear()
