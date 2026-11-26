from datetime import datetime

from app import create_app
from app.models import Offer, OfferResult


def test_supermarket_page_lists_added_berlin_retailers(monkeypatch):
    import app.routes as routes

    class FakeOfferService:
        def get_offers(self, zip_code: str, refresh: bool = False) -> OfferResult:
            return OfferResult(
                offers=[
                    _offer("EDEKA default item", "edeka"),
                    _offer("PENNY extra item", "penny"),
                ],
                fetched_at="2026-06-04T08:00:00+00:00",
                warnings=[],
            )

    monkeypatch.setattr(routes, "datetime", FrozenDateTime)
    monkeypatch.setattr(routes, "offer_service", lambda: FakeOfferService())
    app = create_app()
    response = app.test_client().get("/")

    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "PENNY" in html
    assert "nahkauf" in html
    assert "ALDI Nord" in html
    assert "ALDI Süd" in html
    assert ">Netto<" in html
    assert "Netto Marken-Discount" not in html
    assert 'name="retailer" value="edeka" checked' in html
    assert 'name="retailer" value="aldi-nord" checked' not in html
    assert 'name="retailer" value="aldi-sued" checked' not in html
    assert 'name="retailer" value="rewe" checked' not in html
    assert 'name="retailer" value="lidl" checked' not in html
    assert 'name="retailer" value="penny" checked' not in html
    assert 'name="retailer_filter" value="1"' in html
    assert "EDEKA default item" in html
    assert "PENNY extra item" not in html
    assert '<span class="check-pill-count">1</span>' in html
    assert "data-share-page" in html
    assert "site-footer" in html


def test_supermarket_default_sort_prioritizes_weekly_essentials(monkeypatch):
    import app.routes as routes

    class FakeOfferService:
        def get_offers(self, zip_code: str, refresh: bool = False) -> OfferResult:
            return OfferResult(
                offers=[
                    _offer("Sneaker Aktion", "edeka", category="nonfood", discount_percent=80),
                    _offer("Frische Milch", "edeka", category="dairy", discount_percent=5),
                ],
                fetched_at="2026-06-04T08:00:00+00:00",
                warnings=[],
            )

    monkeypatch.setattr(routes, "datetime", FrozenDateTime)
    monkeypatch.setattr(routes, "offer_service", lambda: FakeOfferService())
    app = create_app()
    response = app.test_client().get("/")

    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert '<option value="essentials" selected' in html
    assert html.index("Frische Milch") < html.index("Sneaker Aktion")


def test_supermarket_page_can_hide_offers_without_prices(monkeypatch):
    import app.routes as routes

    class FakeOfferService:
        def get_offers(self, zip_code: str, refresh: bool = False) -> OfferResult:
            return OfferResult(
                offers=[
                    _offer("Frische Milch", "edeka", category="dairy", price=1.0),
                    _offer("Preis folgt", "edeka", category="dairy", price=None),
                ],
                fetched_at="2026-06-04T08:00:00+00:00",
                warnings=[],
            )

    monkeypatch.setattr(routes, "datetime", FrozenDateTime)
    monkeypatch.setattr(routes, "offer_service", lambda: FakeOfferService())
    app = create_app()
    response = app.test_client().get("/")

    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Frische Milch" in html
    assert "Preis folgt" not in html
    assert '<span class="check-pill-count">1</span>' in html


def test_supermarket_page_can_filter_offers_ending_soon(monkeypatch):
    import app.routes as routes

    class FakeOfferService:
        def get_offers(self, zip_code: str, refresh: bool = False) -> OfferResult:
            return OfferResult(
                offers=[
                    _offer("Heute endet", "edeka", category="dairy", valid_to="2026-06-04T23:59:59+02:00"),
                    _offer("Morgen endet", "edeka", category="dairy", valid_to="2026-06-05T23:59:59+02:00"),
                    _offer("Noch Zeit", "edeka", category="dairy", valid_to="2026-06-07T23:59:59+02:00"),
                ],
                fetched_at="2026-06-04T08:00:00+00:00",
                warnings=[],
            )

    monkeypatch.setattr(routes, "datetime", FrozenDateTime)
    monkeypatch.setattr(routes, "offer_service", lambda: FakeOfferService())
    app = create_app()
    response = app.test_client().get("/?ending=1")

    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Heute endet" in html
    assert "Morgen endet" in html
    assert "Noch Zeit" not in html


def test_supermarket_page_uses_cached_offers_and_queues_refresh_by_default(monkeypatch):
    import app.routes as routes

    calls: list[str] = []
    queued: list[str] = []

    class FakeOfferService:
        def get_cached_offers(self, zip_code: str) -> OfferResult | None:
            calls.append(f"cache:{zip_code}")
            return OfferResult(
                offers=[_offer("Frische Milch", "edeka", category="dairy")],
                fetched_at="2026-06-04T08:00:00+00:00",
                warnings=[],
                from_cache=True,
            )

        def get_offers(self, zip_code: str, refresh: bool = False) -> OfferResult:
            calls.append(f"live:{refresh}")
            return OfferResult(
                offers=[_offer("Frische Milch", "edeka", category="dairy")],
                fetched_at="2026-06-04T08:00:00+00:00",
                warnings=[],
            )

    monkeypatch.setattr(routes, "datetime", FrozenDateTime)
    monkeypatch.setattr(routes, "offer_service", lambda: FakeOfferService())
    monkeypatch.setattr(routes, "_queue_refresh", lambda service, zip_code: queued.append(zip_code))
    app = create_app()

    response = app.test_client().get("/")

    assert response.status_code == 200
    assert calls == ["cache:14195"]
    assert queued == ["14195"]


def test_offers_api_uses_cached_offers_and_queues_refresh_by_default(monkeypatch):
    import app.routes as routes

    calls: list[str] = []
    queued: list[str] = []

    class FakeOfferService:
        def get_cached_offers(self, zip_code: str) -> OfferResult | None:
            calls.append(f"cache:{zip_code}")
            return OfferResult(
                offers=[_offer("Frische Milch", "edeka", category="dairy")],
                fetched_at="2026-06-04T08:00:00+00:00",
                warnings=[],
                from_cache=True,
            )

        def get_offers(self, zip_code: str, refresh: bool = False) -> OfferResult:
            calls.append(f"live:{refresh}")
            return OfferResult(
                offers=[_offer("Frische Milch", "edeka", category="dairy")],
                fetched_at="2026-06-04T08:00:00+00:00",
                warnings=[],
            )

    monkeypatch.setattr(routes, "datetime", FrozenDateTime)
    monkeypatch.setattr(routes, "offer_service", lambda: FakeOfferService())
    monkeypatch.setattr(routes, "_queue_refresh", lambda service, zip_code: queued.append(zip_code))
    app = create_app()

    response = app.test_client().get("/api/offers")

    assert response.status_code == 200
    assert calls == ["cache:14195"]
    assert queued == ["14195"]


def test_supermarket_page_refresh_parameter_still_fetches_synchronously(monkeypatch):
    import app.routes as routes

    calls: list[bool] = []
    queued: list[str] = []

    class FakeOfferService:
        def get_cached_offers(self, zip_code: str) -> OfferResult | None:
            raise AssertionError("refresh=1 should not use the cache-first path")

        def get_offers(self, zip_code: str, refresh: bool = False) -> OfferResult:
            calls.append(refresh)
            return OfferResult(
                offers=[_offer("Frische Milch", "edeka", category="dairy")],
                fetched_at="2026-06-04T08:00:00+00:00",
                warnings=[],
            )

    monkeypatch.setattr(routes, "datetime", FrozenDateTime)
    monkeypatch.setattr(routes, "offer_service", lambda: FakeOfferService())
    monkeypatch.setattr(routes, "_queue_refresh", lambda service, zip_code: queued.append(zip_code))
    app = create_app()

    response = app.test_client().get("/?refresh=1")

    assert response.status_code == 200
    assert calls == [True]
    assert queued == []


def test_load_offers_for_request_falls_back_to_default_cache_on_miss(monkeypatch):
    import app.routes as routes

    calls: list[str] = []
    queued: list[str] = []

    class FakeOfferService:
        def get_cached_offers(self, zip_code: str) -> OfferResult | None:
            calls.append(f"cache:{zip_code}")
            if zip_code == "14195":
                return OfferResult(
                    offers=[_offer("Default PLZ Butter", "edeka", category="dairy")],
                    fetched_at="2026-06-04T08:00:00+00:00",
                    warnings=[],
                    from_cache=True,
                )
            return None

        def get_offers(self, zip_code: str, refresh: bool = False) -> OfferResult:
            calls.append(f"live:{zip_code}:{refresh}")
            raise AssertionError("Should not block on synchronous fetch when default cache is available")

    monkeypatch.setattr(routes, "datetime", FrozenDateTime)
    monkeypatch.setattr(routes, "offer_service", lambda: FakeOfferService())
    monkeypatch.setattr(routes, "_queue_refresh", lambda service, zip_code: queued.append(zip_code))
    app = create_app()

    # Request a cold zip code that has no local cache yet
    response = app.test_client().get("/?zip=80331")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Default PLZ Butter" in html
    # Checked cache for requested zip (miss), then fallback default zip (hit)
    assert calls == ["cache:80331", "cache:14195"]
    # Queued background refresh for requested zip code so it fetches asynchronously
    assert queued == ["80331"]


def test_supermarket_page_shows_all_offers_without_truncating_to_60(monkeypatch):
    import app.routes as routes

    class FakeOfferService:
        def get_offers(self, zip_code: str, refresh: bool = False) -> OfferResult:
            offers = [_offer(f"EDEKA Item {i}", "edeka", price=1.0 + i * 0.01) for i in range(260)]
            return OfferResult(
                offers=offers,
                fetched_at="2026-06-04T08:00:00+00:00",
                warnings=[],
            )

    monkeypatch.setattr(routes, "datetime", FrozenDateTime)
    monkeypatch.setattr(routes, "offer_service", lambda: FakeOfferService())
    app = create_app()

    # 1. By default, all 260 items should be rendered
    response = app.test_client().get("/")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert html.count('data-offer-id="') == 260
    assert "EDEKA Item 0" in html
    assert "EDEKA Item 259" in html

    # 2. If explicit limit is requested, it should be respected
    response_limited = app.test_client().get("/?limit=50")
    html_limited = response_limited.get_data(as_text=True)
    assert html_limited.count('data-offer-id="') == 50


def test_supermarket_page_shows_current_week_midweek_deals(monkeypatch):
    import app.routes as routes

    class FrozenWednesdayDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 11, 25, 12, 0, 0, tzinfo=tz)

    offer = _offer(
        "Kerrygold Butter oder extra",
        "edeka",
        category="dairy",
        price=1.49,
        valid_to="2026-11-28T23:59:59+01:00",
    )
    offer.valid_from = "2026-11-26T00:00:00+01:00"

    class FakeOfferService:
        def get_offers(self, zip_code: str, refresh: bool = False) -> OfferResult:
            return OfferResult(
                offers=[offer],
                fetched_at="2026-11-25T10:00:00+00:00",
                warnings=[],
            )

    fake_service = FakeOfferService()
    monkeypatch.setattr(routes, "datetime", FrozenWednesdayDateTime)
    monkeypatch.setattr(routes, "offer_service", lambda: fake_service)
    app = create_app()
    response = app.test_client().get("/?retailer=edeka&week=current")
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Kerrygold Butter oder extra" in html
    assert "26.11.2026 – 28.11.2026" in html


def test_response_gzip_compression_and_static_caching(monkeypatch):
    import gzip
    import app.routes as routes

    class FakeOfferService:
        def get_offers(self, zip_code: str, refresh: bool = False) -> OfferResult:
            return OfferResult(
                offers=[_offer("Gzip Test Item", "edeka")],
                fetched_at="2026-06-04T08:00:00+00:00",
                warnings=[],
            )

    monkeypatch.setattr(routes, "datetime", FrozenDateTime)
    monkeypatch.setattr(routes, "offer_service", lambda: FakeOfferService())
    app = create_app()
    client = app.test_client()

    # 1. Without gzip header: uncompressed
    resp_raw = client.get("/")
    assert resp_raw.status_code == 200
    assert "Content-Encoding" not in resp_raw.headers
    assert b"Gzip Test Item" in resp_raw.get_data()

    # 2. With gzip header: compressed
    resp_gz = client.get("/", headers={"Accept-Encoding": "gzip, deflate"})
    assert resp_gz.status_code == 200
    assert resp_gz.headers.get("Content-Encoding") == "gzip"
    decompressed = gzip.decompress(resp_gz.get_data())
    assert b"Gzip Test Item" in decompressed

    # 3. Static assets have long-term Cache-Control
    resp_static = client.get("/static/css/main.css")
    assert resp_static.status_code == 200
    assert "public" in resp_static.headers.get("Cache-Control", "")
    assert "31536000" in resp_static.headers.get("Cache-Control", "")


def test_page_falls_back_gracefully_on_upstream_failure(monkeypatch):
    import app.routes as routes

    class FailingOfferService:
        def get_cached_offers(self, zip_code: str):
            if zip_code == "14195":
                return OfferResult(
                    offers=[_offer("Fallback Cached Butter", "edeka")],
                    fetched_at="2026-06-04T08:00:00+00:00",
                    warnings=[],
                    from_cache=True,
                )
            return None

        def get_offers(self, zip_code: str, refresh: bool = False):
            raise RuntimeError("Upstream provider network timeout")

    monkeypatch.setattr(routes, "datetime", FrozenDateTime)
    monkeypatch.setattr(routes, "offer_service", lambda: FailingOfferService())
    app = create_app()

    # Request with refresh=1 where upstream fails
    response = app.test_client().get("/?refresh=1")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    # Must not crash with 500, but fall back to cached data
    assert "Fallback Cached Butter" in html


def test_load_offers_falls_back_to_default_cache_when_requested_zip_cache_is_empty(monkeypatch):
    import app.routes as routes

    class FakeOfferService:
        def get_cached_offers(self, zip_code: str):
            if zip_code == "80331":
                # Cached entry exists but has 0 offers (e.g. all expired)
                return OfferResult(offers=[], fetched_at="2026-06-04T08:00:00+00:00", warnings=[])
            if zip_code == "14195":
                return OfferResult(
                    offers=[_offer("Default PLZ Deals", "edeka")],
                    fetched_at="2026-06-04T08:00:00+00:00",
                    warnings=[],
                )
            return None

        def get_offers(self, zip_code: str, refresh: bool = False):
            raise AssertionError("Should not block on network when fallback cache has deals")

    monkeypatch.setattr(routes, "datetime", FrozenDateTime)
    monkeypatch.setattr(routes, "offer_service", lambda: FakeOfferService())
    monkeypatch.setattr(routes, "_queue_refresh", lambda service, zip_code: None)
    app = create_app()

    response = app.test_client().get("/?zip=80331")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Default PLZ Deals" in html


def _offer(
    title: str,
    retailer_slug: str,
    category: str = "other",
    discount_percent: float | None = None,
    price: float | None = 1.0,
    valid_to: str = "2026-06-07T23:59:59+02:00",
) -> Offer:
    return Offer(
        id=title,
        source_offer_id=1,
        retailer=retailer_slug,
        retailer_slug=retailer_slug,
        title=title,
        brand=None,
        category=category,
        price=price,
        old_price=None,
        unit_price=None,
        unit=None,
        discount_percent=discount_percent,
        description="",
        valid_from="2026-06-01T00:00:00+02:00",
        valid_to=valid_to,
        image_url=None,
        source_url="https://example.test",
    )


class FrozenDateTime(datetime):
    @classmethod
    def now(cls, tz=None):
        return datetime(2026, 6, 4, tzinfo=tz)
