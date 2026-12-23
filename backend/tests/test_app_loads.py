"""The whole app imports - catches circular imports between modules, which
unit tests of single modules don't load in the order the server does."""


def test_the_api_app_imports_and_lists_its_routes():
    from app import main

    paths = {route.path for route in main.app.routes}
    for path in (
        "/api/dashboard/overview",
        "/api/assets/{symbol}/fundamentals",
        "/api/assets/{symbol}/leverage",
        "/api/assets/{symbol}/watch-followup",
        "/api/method",
    ):
        assert path in paths
