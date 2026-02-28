"""
app/connectors/weather_connector.py
─────────────────────────────────────
OpenWeather API connector – fetches current weather for a city.

Endpoint used:
    GET /weather?q={city}&appid={key}&units=metric

Authentication:
    API key passed as a query parameter (appid).

OOP note:
    WeatherConnector inherits BaseConnector exactly like GitHubConnector,
    demonstrating polymorphism: the same sync() call works identically for
    completely different upstream APIs.
"""

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from config.settings import get_settings
from app.connectors.base_connector import BaseConnector
from app.models.database import SessionLocal
from app.models.orm_models import WeatherRecord
from app.utils.exceptions import DataTransformError
from app.utils.logger import get_logger

logger = get_logger(__name__)
settings = get_settings()


class WeatherConnector(BaseConnector):
    """Connector for the OpenWeatherMap current-weather API."""

    def __init__(self):
        super().__init__(name="OpenWeather")

    # ── Abstract method implementations ────────────────────────────────────────

    def _build_headers(self) -> dict[str, str]:
        # OpenWeather uses query-param auth, not header auth.
        # We still return a sensible Accept header.
        return {"Accept": "application/json"}

    def fetch(self, city: str = "London") -> dict:
        """
        Fetch current weather data for *city*.

        Args:
            city: City name (e.g. "London", "Mumbai", "New York").

        Returns:
            Raw weather dict from the OpenWeather API.
        """
        url = f"{settings.openweather_base_url}/weather"
        params = {
            "q": city,
            "appid": settings.openweather_api_key,
            "units": "metric",  # Celsius
        }
        self.logger.info(f"Fetching weather for city='{city}'")
        return self._make_request(url, params=params)

    def transform(self, raw_data: dict) -> list[WeatherRecord]:
        """
        Normalise raw OpenWeather dict → list containing one WeatherRecord.

        Returns a list (even though it's a single record) to stay consistent
        with the BaseConnector contract.
        """
        try:
            record = WeatherRecord(
                city=raw_data["name"],
                country=raw_data["sys"]["country"],
                temperature_c=raw_data["main"]["temp"],
                feels_like_c=raw_data["main"]["feels_like"],
                humidity=raw_data["main"]["humidity"],
                pressure=raw_data["main"]["pressure"],
                weather_main=raw_data["weather"][0]["main"],
                weather_description=raw_data["weather"][0]["description"],
                wind_speed=raw_data["wind"]["speed"],
                visibility=raw_data.get("visibility"),
                recorded_at=datetime.fromtimestamp(
                    raw_data["dt"], tz=timezone.utc
                ).replace(tzinfo=None),
            )
        except (KeyError, IndexError, TypeError) as exc:
            raise DataTransformError(
                f"Weather transform failed: {exc}. Raw keys: {list(raw_data.keys())}"
            ) from exc

        self.logger.info(
            f"Transformed weather record: {record.city}, {record.temperature_c}°C"
        )
        return [record]

    def store(self, records: list[WeatherRecord]) -> int:
        """
        Insert WeatherRecord rows.

        Weather snapshots are *append-only* – each sync call creates a new
        time-series entry so we can track how conditions change over time.
        """
        if not records:
            return 0

        db: Session = SessionLocal()
        try:
            db.add_all(records)
            db.commit()
            self.logger.info(f"Stored {len(records)} weather record(s).")
            return len(records)
        except Exception as exc:
            db.rollback()
            self.logger.error(f"DB error during weather store: {exc}")
            raise
        finally:
            db.close()
