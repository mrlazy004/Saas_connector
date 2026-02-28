"""
app/models/orm_models.py
─────────────────────────
SQLAlchemy ORM models (tables).

OOP note: Each model is a class whose attributes map 1-to-1 to DB columns.
Inheritance from Base wires the class into SQLAlchemy's metadata registry.
"""

from datetime import datetime
from sqlalchemy import (
    BigInteger, Boolean, DateTime, Float,
    Integer, String, Text, func,
)
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


class GitHubRepository(Base):
    """Stores processed GitHub repository records."""

    __tablename__ = "github_repositories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    repo_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(512), nullable=False)
    owner: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    language: Mapped[str | None] = mapped_column(String(100), nullable=True)
    stars: Mapped[int] = mapped_column(Integer, default=0)
    forks: Mapped[int] = mapped_column(Integer, default=0)
    open_issues: Mapped[int] = mapped_column(Integer, default=0)
    is_private: Mapped[bool] = mapped_column(Boolean, default=False)
    html_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    created_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Audit column – when WE ingested this record
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    def __repr__(self) -> str:
        return f"<GitHubRepository id={self.repo_id} name={self.full_name!r}>"


class WeatherRecord(Base):
    """Stores processed OpenWeather current-weather records."""

    __tablename__ = "weather_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    city: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    country: Mapped[str] = mapped_column(String(10), nullable=False)
    temperature_c: Mapped[float] = mapped_column(Float, nullable=False)
    feels_like_c: Mapped[float] = mapped_column(Float, nullable=False)
    humidity: Mapped[int] = mapped_column(Integer, nullable=False)
    pressure: Mapped[int] = mapped_column(Integer, nullable=False)
    weather_main: Mapped[str] = mapped_column(String(100), nullable=False)
    weather_description: Mapped[str] = mapped_column(String(255), nullable=False)
    wind_speed: Mapped[float] = mapped_column(Float, nullable=False)
    visibility: Mapped[int | None] = mapped_column(Integer, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    def __repr__(self) -> str:
        return f"<WeatherRecord city={self.city!r} temp={self.temperature_c}°C>"
