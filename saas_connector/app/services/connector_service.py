"""
app/services/connector_service.py
───────────────────────────────────
Service layer: orchestrates connector calls and query operations.

Keeping business logic here (rather than in route handlers) makes it:
  - Independently testable without HTTP infrastructure
  - Reusable across multiple routes or future CLI commands
  - Easy to extend with caching, feature flags, metrics, etc.

OOP note:
    ConnectorService uses composition (it *has a* GitHubConnector and a
    WeatherConnector) rather than inheritance.  This avoids tight coupling
    between the service layer and specific connector implementations.
"""

from sqlalchemy.orm import Session

from app.connectors.github_connector import GitHubConnector
from app.connectors.weather_connector import WeatherConnector
from app.models.orm_models import GitHubRepository, WeatherRecord
from app.utils.logger import get_logger

logger = get_logger(__name__)


class ConnectorService:
    """
    Application service for syncing and querying connector data.

    Injecting connectors via __init__ (Dependency Injection) makes it
    trivial to pass mock connectors during unit tests.
    """

    def __init__(
        self,
        github: GitHubConnector | None = None,
        weather: WeatherConnector | None = None,
    ):
        self._github = github or GitHubConnector()
        self._weather = weather or WeatherConnector()

    # ── Sync operations ────────────────────────────────────────────────────────

    def sync_github(self, username: str, per_page: int) -> dict:
        """Run the GitHub Fetch → Transform → Store pipeline."""
        logger.info(f"Service: sync_github(username={username!r}, per_page={per_page})")
        return self._github.sync(username=username, per_page=per_page)

    def sync_weather(self, city: str) -> dict:
        """Run the OpenWeather Fetch → Transform → Store pipeline."""
        logger.info(f"Service: sync_weather(city={city!r})")
        return self._weather.sync(city=city)

    # ── Query operations ───────────────────────────────────────────────────────

    @staticmethod
    def list_github_repos(
        db: Session, owner: str | None = None, limit: int = 50
    ) -> list[GitHubRepository]:
        """Return stored GitHub repos, optionally filtered by owner."""
        query = db.query(GitHubRepository)
        if owner:
            query = query.filter(GitHubRepository.owner == owner)
        return query.order_by(GitHubRepository.stars.desc()).limit(limit).all()

    @staticmethod
    def list_weather_records(
        db: Session, city: str | None = None, limit: int = 50
    ) -> list[WeatherRecord]:
        """Return stored weather records, optionally filtered by city."""
        query = db.query(WeatherRecord)
        if city:
            query = query.filter(WeatherRecord.city.ilike(f"%{city}%"))
        return query.order_by(WeatherRecord.recorded_at.desc()).limit(limit).all()
