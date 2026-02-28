"""
app/connectors/github_connector.py
────────────────────────────────────
GitHub API connector – fetches public repositories for a given user/org.

Endpoint used:
    GET /users/{username}/repos
    GET /orgs/{org}/repos

Authentication:
    Bearer token via the Authorization header (GitHub PAT).
    Without a token the rate limit is 60 req/hr; with one it's 5000 req/hr.

OOP note:
    GitHubConnector inherits BaseConnector and overrides the four abstract
    methods.  The sync() orchestration method is NOT overridden – inherited
    as-is, demonstrating the Template Method pattern in practice.
"""

from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session
from sqlalchemy.dialects.mysql import insert as mysql_insert

from config.settings import get_settings
from app.connectors.base_connector import BaseConnector
from app.models.database import SessionLocal
from app.models.orm_models import GitHubRepository
from app.utils.exceptions import DataTransformError
from app.utils.logger import get_logger

logger = get_logger(__name__)
settings = get_settings()


class GitHubConnector(BaseConnector):
    """Connector for the GitHub REST API (repositories endpoint)."""

    def __init__(self):
        super().__init__(name="GitHub")

    # ── Abstract method implementations ────────────────────────────────────────

    def _build_headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {settings.github_token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    def fetch(self, username: str = "torvalds", per_page: int = 10) -> list[dict]:
        """
        Fetch repositories for *username* from the GitHub API.

        Args:
            username:  GitHub user or organisation login.
            per_page:  Number of repos to retrieve (max 100).

        Returns:
            List of raw repository dicts as returned by the API.
        """
        url = f"{settings.github_base_url}/users/{username}/repos"
        params = {"per_page": min(per_page, 100), "sort": "updated", "direction": "desc"}
        self.logger.info(f"Fetching GitHub repos for user='{username}' per_page={per_page}")
        return self._make_request(url, params=params)

    def transform(self, raw_data: list[dict]) -> list[GitHubRepository]:
        """
        Normalise raw GitHub API dicts → GitHubRepository ORM instances.

        • Converts ISO 8601 date strings to Python datetime objects.
        • Extracts the owner login from the nested owner object.
        • Falls back to safe defaults for nullable fields.
        """
        records: list[GitHubRepository] = []
        for item in raw_data:
            try:
                records.append(
                    GitHubRepository(
                        repo_id=item["id"],
                        name=item["name"],
                        full_name=item["full_name"],
                        owner=item["owner"]["login"],
                        description=item.get("description"),
                        language=item.get("language"),
                        stars=item.get("stargazers_count", 0),
                        forks=item.get("forks_count", 0),
                        open_issues=item.get("open_issues_count", 0),
                        is_private=item.get("private", False),
                        html_url=item["html_url"],
                        created_at=self._parse_dt(item.get("created_at")),
                        updated_at=self._parse_dt(item.get("updated_at")),
                    )
                )
            except (KeyError, TypeError) as exc:
                raise DataTransformError(
                    f"GitHub transform failed on item id={item.get('id')}: {exc}"
                ) from exc

        self.logger.info(f"Transformed {len(records)} GitHub repository records.")
        return records

    def store(self, records: list[GitHubRepository]) -> int:
        """
        Upsert GitHubRepository records into MySQL.

        Uses INSERT … ON DUPLICATE KEY UPDATE so re-running the sync
        updates existing rows rather than raising a duplicate-key error.
        """
        if not records:
            return 0

        db: Session = SessionLocal()
        try:
            stored = 0
            for rec in records:
                stmt = (
                    mysql_insert(GitHubRepository)
                    .values(
                        repo_id=rec.repo_id,
                        name=rec.name,
                        full_name=rec.full_name,
                        owner=rec.owner,
                        description=rec.description,
                        language=rec.language,
                        stars=rec.stars,
                        forks=rec.forks,
                        open_issues=rec.open_issues,
                        is_private=rec.is_private,
                        html_url=rec.html_url,
                        created_at=rec.created_at,
                        updated_at=rec.updated_at,
                    )
                    .on_duplicate_key_update(
                        name=rec.name,
                        description=rec.description,
                        stars=rec.stars,
                        forks=rec.forks,
                        open_issues=rec.open_issues,
                        updated_at=rec.updated_at,
                    )
                )
                db.execute(stmt)
                stored += 1
            db.commit()
            self.logger.info(f"Stored/updated {stored} GitHub repository records.")
            return stored
        except Exception as exc:
            db.rollback()
            self.logger.error(f"DB error during GitHub store: {exc}")
            raise
        finally:
            db.close()

    # ── Private helpers ────────────────────────────────────────────────────────

    @staticmethod
    def _parse_dt(value: str | None) -> datetime | None:
        """Parse ISO 8601 string (e.g. '2023-01-15T12:00:00Z') to datetime."""
        if not value:
            return None
        try:
            return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
        except ValueError:
            return None
