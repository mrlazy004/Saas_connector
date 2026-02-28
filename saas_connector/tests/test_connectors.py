"""
tests/test_connectors.py
──────────────────────────
Unit tests for the connector transform methods.
No HTTP calls; raw dicts are passed directly to transform().
"""

import pytest
from datetime import datetime
from unittest.mock import MagicMock, patch

from app.connectors.github_connector import GitHubConnector
from app.connectors.weather_connector import WeatherConnector
from app.utils.exceptions import DataTransformError


# ── Helpers: sample raw API payloads ──────────────────────────────────────────

def _github_repo_payload(repo_id: int = 1) -> dict:
    return {
        "id": repo_id,
        "name": "linux",
        "full_name": "torvalds/linux",
        "owner": {"login": "torvalds"},
        "description": "Linux kernel source tree",
        "language": "C",
        "stargazers_count": 170_000,
        "forks_count": 50_000,
        "open_issues_count": 300,
        "private": False,
        "html_url": "https://github.com/torvalds/linux",
        "created_at": "2011-09-04T22:48:12Z",
        "updated_at": "2024-01-01T00:00:00Z",
    }


def _weather_payload(city: str = "London") -> dict:
    return {
        "name": city,
        "sys": {"country": "GB"},
        "main": {
            "temp": 15.5,
            "feels_like": 14.0,
            "humidity": 80,
            "pressure": 1012,
        },
        "weather": [{"main": "Clouds", "description": "overcast clouds"}],
        "wind": {"speed": 5.2},
        "visibility": 10000,
        "dt": 1704067200,  # 2024-01-01 00:00:00 UTC
    }


# ── GitHub transform tests ─────────────────────────────────────────────────────

class TestGitHubTransform:

    @pytest.fixture
    def connector(self):
        return GitHubConnector()

    def test_transform_single_repo(self, connector):
        records = connector.transform([_github_repo_payload()])
        assert len(records) == 1
        r = records[0]
        assert r.repo_id == 1
        assert r.name == "linux"
        assert r.owner == "torvalds"
        assert r.stars == 170_000
        assert r.is_private is False

    def test_transform_multiple_repos(self, connector):
        raw = [_github_repo_payload(i) for i in range(1, 6)]
        records = connector.transform(raw)
        assert len(records) == 5

    def test_transform_datetime_parsing(self, connector):
        records = connector.transform([_github_repo_payload()])
        assert isinstance(records[0].created_at, datetime)

    def test_transform_missing_key_raises(self, connector):
        bad = {"id": 99}  # Missing required fields
        with pytest.raises(DataTransformError):
            connector.transform([bad])

    def test_transform_empty_list(self, connector):
        assert connector.transform([]) == []

    def test_transform_null_description(self, connector):
        payload = _github_repo_payload()
        payload["description"] = None
        records = connector.transform([payload])
        assert records[0].description is None


# ── Weather transform tests ────────────────────────────────────────────────────

class TestWeatherTransform:

    @pytest.fixture
    def connector(self):
        return WeatherConnector()

    def test_transform_single_record(self, connector):
        records = connector.transform(_weather_payload())
        assert len(records) == 1
        r = records[0]
        assert r.city == "London"
        assert r.country == "GB"
        assert r.temperature_c == 15.5
        assert r.humidity == 80

    def test_transform_recorded_at_is_datetime(self, connector):
        records = connector.transform(_weather_payload())
        assert isinstance(records[0].recorded_at, datetime)

    def test_transform_missing_main_raises(self, connector):
        bad = {"name": "X", "sys": {"country": "XX"}}  # Missing 'main'
        with pytest.raises(DataTransformError):
            connector.transform(bad)

    def test_transform_optional_visibility(self, connector):
        payload = _weather_payload()
        del payload["visibility"]
        records = connector.transform(payload)
        assert records[0].visibility is None
