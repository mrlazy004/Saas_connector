"""
app/services/schemas.py
────────────────────────
Pydantic v2 schemas for request validation and response serialisation.

OOP note:
    Each schema is a Pydantic BaseModel subclass.  Pydantic uses Python's
    class inheritance to provide:
      - Field validation (type coercion, constraints)
      - JSON serialisation / deserialisation
      - OpenAPI schema generation (FastAPI uses these automatically)
"""

from datetime import datetime
from pydantic import BaseModel, Field


# ── GitHub schemas ─────────────────────────────────────────────────────────────

class GitHubSyncRequest(BaseModel):
    username: str = Field(default="torvalds", description="GitHub user or org login")
    per_page: int = Field(default=10, ge=1, le=100, description="Repos to fetch (1-100)")


class GitHubRepoResponse(BaseModel):
    id: int
    repo_id: int
    name: str
    full_name: str
    owner: str
    description: str | None
    language: str | None
    stars: int
    forks: int
    open_issues: int
    is_private: bool
    html_url: str
    created_at: datetime | None
    updated_at: datetime | None
    ingested_at: datetime

    model_config = {"from_attributes": True}  # enable ORM mode


# ── Weather schemas ────────────────────────────────────────────────────────────

class WeatherSyncRequest(BaseModel):
    city: str = Field(default="London", description="City name to fetch weather for")


class WeatherRecordResponse(BaseModel):
    id: int
    city: str
    country: str
    temperature_c: float
    feels_like_c: float
    humidity: int
    pressure: int
    weather_main: str
    weather_description: str
    wind_speed: float
    visibility: int | None
    recorded_at: datetime
    ingested_at: datetime

    model_config = {"from_attributes": True}


# ── Generic response wrappers ──────────────────────────────────────────────────

class SyncResponse(BaseModel):
    """Returned by every sync endpoint."""
    connector: str
    records_stored: int
    elapsed_seconds: float
    message: str = "Sync completed successfully."


class ErrorResponse(BaseModel):
    """Returned on error."""
    error: str
    detail: str | None = None
