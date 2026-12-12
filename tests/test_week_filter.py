from datetime import date, datetime

from app.models import Offer
from app.routes import build_retailer_week_status, filter_offers_by_week


def test_filter_offers_by_week_separates_current_and_next_week():
    today = date(2026, 5, 30)
    current = _offer("current", "2026-05-26T00:00:00+02:00", "2026-05-30T23:59:59+02:00")
    next_week = _offer("next", "2026-06-01T00:00:00+02:00", "2026-06-07T23:59:59+02:00")
    expired = _offer("expired", "2026-05-19T00:00:00+02:00", "2026-05-24T23:59:59+02:00")

    assert filter_offers_by_week([current, next_week, expired], "current", today=today) == [current]
    assert filter_offers_by_week([current, next_week, expired], "next", today=today) == [next_week]


def test_filter_offers_by_week_uses_berlin_date_for_utc_timestamps():
    today = date(2026, 5, 30)
    next_week = _offer("next", "2026-05-31T22:00:00Z", "2026-06-06T21:59:59Z")

    assert filter_offers_by_week([next_week], "next", today=today) == [next_week]


def test_build_retailer_week_status_reports_missing_next_week_sources(monkeypatch):
    import app.routes as routes

    monkeypatch.setattr(routes, "datetime", FrozenDateTime)
    offers = [
        _offer("lidl-next", "2026-06-08T00:00:00+02:00", "2026-06-14T23:59:59+02:00", "lidl"),
        _offer("edeka-current", "2026-06-01T00:00:00+02:00", "2026-06-06T23:59:59+02:00", "edeka"),
    ]

    status = build_retailer_week_status(offers, {"edeka": "EDEKA", "lidl": "Lidl"}, "next")

    assert status["available"] == [{"slug": "lidl", "label": "Lidl", "count": 1}]
    assert status["missing"] == [{"slug": "edeka", "label": "EDEKA", "count": 0}]


def _offer(identifier: str, valid_from: str, valid_to: str, retailer_slug: str = "rewe") -> Offer:
    return Offer(
        id=identifier,
        source_offer_id=1,
        retailer="REWE",
        retailer_slug=retailer_slug,
        title=identifier,
        brand=None,
        category="other",
        price=1.0,
        old_price=None,
        unit_price=None,
        unit=None,
        discount_percent=None,
        description="",
        valid_from=valid_from,
        valid_to=valid_to,
        image_url=None,
        source_url="https://example.test",
    )


class FrozenDateTime(datetime):
    @classmethod
    def now(cls, tz=None):
        return datetime(2026, 6, 4, tzinfo=tz)


def test_filter_offers_by_week_includes_overlapping_next_week_offers():
    today = date(2026, 5, 30)  # Saturday
    # Next week starts Monday 2026-06-01 to Sunday 2026-06-07
    spanning = _offer("spanning", "2026-05-28T00:00:00+02:00", "2026-06-03T23:59:59+02:00")
    ends_this_week = _offer("ends_now", "2026-05-25T00:00:00+02:00", "2026-05-30T23:59:59+02:00")

    next_offers = filter_offers_by_week([spanning, ends_this_week], "next", today=today)
    assert spanning in next_offers
    assert ends_this_week not in next_offers


def test_supermarket_page_removes_next_week_tab_and_stays_current_on_sunday(monkeypatch):
    import app.routes as routes
    from app import create_app
    from app.models import OfferResult

    class SundayDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 6, 7, 10, 0, 0, tzinfo=tz)  # 2026-06-07 is Sunday

    class FakeOfferService:
        def get_offers(self, zip_code: str, refresh: bool = False) -> OfferResult:
            return OfferResult(
                offers=[
                    _offer("Current Week Deal", "2026-06-01T00:00:00+02:00", "2026-06-07T23:59:59+02:00", "edeka"),
                    _offer("Next Week Deal", "2026-06-08T00:00:00+02:00", "2026-06-14T23:59:59+02:00", "edeka"),
                ],
                fetched_at="2026-06-07T08:00:00+00:00",
                warnings=[],
            )

    monkeypatch.setattr(routes, "datetime", SundayDateTime)
    monkeypatch.setattr(routes, "offer_service", lambda: FakeOfferService())
    app = create_app()
    response = app.test_client().get("/")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "week-switch" not in html
    assert "Nächste Woche" not in html
    assert "Current Week Deal" in html
    assert "Next Week Deal" not in html


def test_current_week_includes_deals_starting_later_in_current_week():
    # Wednesday Nov 25, 2026
    today = date(2026, 11, 25)
    # Deal starts Thursday Nov 26 and ends Saturday Nov 28
    thursday_deal = _offer("kerrygold", "2026-11-26T00:00:00+01:00", "2026-11-28T23:59:59+01:00", "edeka")
    # Expired deal that ended Tuesday Nov 24
    expired_deal = _offer("expired", "2026-11-23T00:00:00+01:00", "2026-11-24T23:59:59+01:00", "edeka")
    # Next week deal that starts Monday Nov 30
    next_week_deal = _offer("next_week", "2026-11-30T00:00:00+01:00", "2026-12-05T23:59:59+01:00", "edeka")

    current_offers = filter_offers_by_week([thursday_deal, expired_deal, next_week_deal], "current", today=today)
    assert thursday_deal in current_offers
    assert expired_deal not in current_offers
    assert next_week_deal not in current_offers


