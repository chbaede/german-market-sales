import gzip

from flask import Flask, Response, request

from .config import Config
from .routes import bp
from .services.formatting import (
    format_amount_value,
    format_date_de,
    format_eur_display,
    format_percent_display,
)
from .services.translations import translate_text


def create_app(config_object: type[Config] = Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_object)
    config_object.CACHE_DIR.mkdir(parents=True, exist_ok=True)

    register_template_filters(app)
    register_response_handlers(app)
    app.register_blueprint(bp)

    if app.config.get("AUTO_REFRESH_ENABLED", True) and not app.config.get("TESTING", False):
        from .services.scheduler import AutoRefreshScheduler

        scheduler = AutoRefreshScheduler(
            app=app,
            check_interval_seconds=int(app.config.get("SCHEDULER_CHECK_INTERVAL_SECONDS", 900)),
            max_cache_age_hours=int(app.config.get("SCHEDULER_MAX_CACHE_AGE_HOURS", 168)),
        )
        scheduler.start()
        app.extensions["auto_scheduler"] = scheduler

    return app


def register_response_handlers(app: Flask) -> None:
    @app.after_request
    def compress_and_cache_response(response: Response) -> Response:
        # Cache static assets to avoid repeated mobile downloads
        if request.path.startswith("/static/"):
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"

        # Compress text-based responses if client accepts gzip
        accept_encoding = request.headers.get("Accept-Encoding", "")
        if (
            "gzip" in accept_encoding
            and response.status_code < 300
            and not response.headers.get("Content-Encoding")
            and not response.direct_passthrough
            and response.mimetype
            in (
                "text/html",
                "application/json",
                "text/css",
                "application/javascript",
                "text/xml",
                "application/xml",
                "image/svg+xml",
            )
        ):
            data = response.get_data()
            if len(data) >= 512:
                compressed = gzip.compress(data, compresslevel=6)
                response.set_data(compressed)
                response.headers["Content-Encoding"] = "gzip"
                response.headers["Content-Length"] = len(compressed)
                response.headers["Vary"] = "Accept-Encoding"

        return response


def register_template_filters(app: Flask) -> None:
    app.add_template_filter(format_eur_display, name="eur")
    app.add_template_filter(format_percent_display, name="pct")
    app.add_template_filter(format_amount_value, name="amount")
    app.add_template_filter(format_date_de, name="date_de")
    app.add_template_filter(translate_text, name="ko_text")
